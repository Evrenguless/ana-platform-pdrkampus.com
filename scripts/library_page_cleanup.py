#!/usr/bin/env python3
"""Kütüphane sayfalarındaki ortak kalıp metni kaldırır.

Aralık 2026 ölçümü: açık kütüphane sayfalarının ortanca 268 kelimesinin yalnızca
37'si o sayfaya özeldi; aynı cümleler 3.900'den fazla sayfada geçiyordu. Bu betik
yayımlanmış /kutuphane/<sayfa>/ sayfalarında:

  * bütün sayfalarda aynı olan öneri, kullanım ve "kapsam" bölümlerini kaldırır,
  * elle yazılmış bölümleri (özgün içerik, belge notları, soru-cevap) görünür tutar,
  * giriş cümlesini ve açıklamayı belgenin kendi bilgilerinden kurar,
  * "İlgili kaynaklar"ı konu ve başlık yakınlığına göre dizine açık sayfalardan seçer,
  * kutuphane.html?q=... bağlantısını gerçek bir konu sayfasına çevirir ya da kaldırır.

Dosyalar, resmî bağlantılar, adresler ve canonical değişmez. İdempotenttir.
Kullanım: python scripts/library_page_cleanup.py [--check] [--refresh-related]
"""
import argparse
import html
import json
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E = html.escape
UNKNOWN = {'', 'Belirtilmiyor', 'Belirtilmemiş', 'None'}

MAIN = re.compile(r'(<section class="resource-viewer".*?</section>)(.*)(</div><aside class="resource-sidebar">)', re.S)
ORIGINAL = re.compile(r'(?:<section class="resource-editorial">)?<details class="resource-original">(.*)</details>(?:</section>)?', re.S)
SECTION = re.compile(r'<section class="(?:resource-editorial|catalog-card)"[^>]*>.*?</section>', re.S)
RELATED = re.compile(r'<section class="resource-editorial" data-resource-related>.*?</section>', re.S)
LEAD = re.compile(r'<p class="resource-lead">.*?</p>', re.S)
GENERIC_LEAD = re.compile(
    r'kademesi için .*?; dosya önizlemesi, konu bilgileri ve kullanım önerileri\.|'
    r'kaynağını bu sayfadan inceleyebilir, özgün yayıncı bağlantısından açabilirsiniz\.')
GENERIC_DESC = re.compile(
    r'Kaynak bilgileri ve resmî dosya bağlantısı PDR Kampüs|kademe ve belge bilgileri\.$|'
    r'belge önizlemesi ve kullanım önerileri\.$|dosya önizlemesi, konu bilgileri ve kullanım önerileri')
GENERIC_HEADING = re.compile(
    r'.* hakkında$|Bu .* nasıl kullanılır\?$|Bu sürümle çalışırken$|Hangi çalışma için kullanılabilir\?$|'
    r'Kaynağı kullanmadan önce$|Materyali kullanmadan önce$|Kaynak bilgileri$|'
    r'Belge bilgileri ve resmî bağlantılar$|Kaynağın hedef kitlesi ve bağlantıları$|İlgili kaynaklar$')
TIP = re.compile(r'<section class="resource-tip">.*?</section>', re.S)

# Konu veya tür -> dizine açık merkez sayfa. Karşılığı olmayan kutu kaldırılır.
HUBS = [
    # Konu koleksiyonları (scripts/build_topic_collections.py)
    (r'selamlaş', '/materyaller/selamlasma/', 'Selamlaşma materyalleri'),
    (r'sınır koy|sınırlar', '/materyaller/sinir-koyma/', 'Sınır koyma materyalleri'),
    (r'otokontrol|öz ?denetim|öz ?disiplin', '/materyaller/otokontrol/', 'Otokontrol materyalleri'),
    (r'etik davranış|dijital etik', '/materyaller/etik-davranis/', 'Etik davranış materyalleri'),
    (r'bilinçli teknoloji|teknoloji bağımlılığı|dijital bağımlılık|dijital ebeveyn', '/materyaller/bilincli-teknoloji-kullanimi/', 'Bilinçli teknoloji kullanımı materyalleri'),
    (r'verimli ders|ders çalışma|zaman yönetimi', '/materyaller/verimli-ders-calisma/', 'Verimli ders çalışma materyalleri'),
    (r'^(?!.*(kadın|zorba)).*şiddet', '/materyaller/siddeti-onleme/', 'Şiddeti önleme materyalleri'),
    (r'siber', '/konu/siber-zorbalik/', 'Siber zorbalık rehberi'),
    (r'zorba', '/konu/akran-zorbaligi/', 'Akran zorbalığı rehberi'),
    (r'\bbep\b', '/bep/nasil-hazirlanir/', 'BEP nasıl hazırlanır?'),
    (r'\byks\b', '/yks/', 'YKS rehberi'),
    (r'\blgs\b', '/lgs/', 'LGS rehberi'),
    (r'kariyer|meslek', '/kariyer/kariyer-planlama/', 'Kariyer planlama rehberi'),
    (r'kriz|yas\b', '/kriz/', 'Kriz ve yas rehberi'),
    (r'bireyi tanıma|gözlem|envanter', '/konu/ogrenciyi-tanima/', 'Öğrenciyi tanıma rehberi'),
    (r'problem çözme', '/konu/problem-cozme-becerileri/', 'Problem çözme becerileri rehberi'),
    (r'sınıf rehberli', '/konu/sinif-rehberligi-etkinlikleri/', 'Sınıf rehberliği etkinlikleri'),
    (r'\bform\b|tutanak|dilekçe', '/konu/rehberlik-formlari/', 'Rehberlik formları'),
    (r'\bpano|afiş', '/materyaller/pano-materyalleri/', 'Rehberlik pano materyalleri'),
    (r'sunum|sunu\b', '/materyaller/sunumlar/', 'Rehberlik sunumları'),
    (r'etkinlik', '/materyaller/etkinlikler/', 'Rehberlik etkinlikleri'),
]


def lower(text):
    return text.replace('I', 'ı').replace('İ', 'i').lower()


def plain(markup):
    return html.unescape(re.sub(r'<[^>]+>', '', markup)).strip()


def load(name, default):
    path = ROOT / name
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def heading(section):
    match = re.search(r'<h[23][^>]*>(.*?)</h[23]>', section, re.S)
    return plain(match.group(1)) if match else ''


def infobox(source):
    match = re.search(r'<section class="resource-infobox">.*?</section>', source, re.S)
    return {plain(k): plain(v) for k, v in re.findall(r'<dt>(.*?)</dt><dd>(.*?)</dd>', match.group(0), re.S)} if match else {}


def h1_of(source):
    return plain(re.search(r'<h1>(.*?)</h1>', source, re.S).group(1))


def resource_id(source):
    match = re.search(r'id="resourcePreviewData">(.*?)</script>', source, re.S)
    return json.loads(match.group(1).replace('\\u003c', '<')).get('id') if match else None


def summary(facts):
    """Belgenin kayıtlı bilgilerinden tek cümle: kurum, kademe, uzunluk, tür, biçim."""
    level = facts.get('Kademe', '')
    size = facts.get('Belge uzunluğu') or facts.get('Sunum uzunluğu') or ''
    kind = lower(facts.get('Materyal türü') or 'belge').split(' / ')[0]
    fmt = facts.get('Dosya biçimi', '')
    source = facts.get('Kaynak kurum', '').split(' · ')[-1]
    parts = []
    if level not in UNKNOWN:
        parts.append('Tüm kademeler için' if level.startswith('Tüm') else level + ' için')
    if re.fullmatch(r'\d+ (?:sayfa|slayt)', size):
        parts.append(size + 'lık')
    sentence = ' '.join(parts + [kind])
    sentence = ('İ' if sentence[0] == 'i' else sentence[0].upper()) + sentence[1:] + (' (' + fmt + ').' if fmt else '.')
    return sentence + (' Yayımlayan: ' + source + '.' if source not in UNKNOWN else '')


STOP = set('ve ile için bir pdf docx pptx xlsx sayfa meb ram the of 2023 2024 2025 2026 2027'.split())


def tokens(text):
    text = unicodedata.normalize('NFKD', lower(text).replace('ı', 'i')).encode('ascii', 'ignore').decode()
    return {t[:7] for t in re.findall(r'[a-z0-9]{3,}', text) if t not in STOP}


@lru_cache(maxsize=1)
def open_pages():
    """Dizine açık kütüphane sayfaları: ilgili kaynak adayları."""
    from apply_index_policy import explicit_allowlist
    rows = []
    for route in sorted(explicit_allowlist()):
        path = ROOT / route / 'index.html'
        if not route.startswith('kutuphane/') or route.startswith('kutuphane/katalog') or not path.exists():
            continue
        source = path.read_text(encoding='utf-8')
        if 'http-equiv="refresh"' in source or 'resource-infobox' not in source or 'content="noindex' in source:
            continue
        facts = infobox(source)
        rows.append({'route': '/' + route + '/', 'title': h1_of(source), 'facts': facts, 'id': resource_id(source),
                     'tokens': tokens(h1_of(source) + ' ' + facts.get('Konu', ''))})
    counts = Counter(t for row in rows for t in row['tokens'])
    return rows, {t: math.log(len(rows) / n) for t, n in counts.items()}


def related_section(route, title, facts, limit=6):
    rows, weight = open_pages()
    own = tokens(title + ' ' + facts.get('Konu', ''))
    scored = []
    for row in rows:
        if row['route'] == route or row['title'] == title:
            continue
        shared = sum(weight[t] for t in own & row['tokens'])
        if not shared:
            continue
        same_level = facts.get('Kademe') not in UNKNOWN and facts.get('Kademe') == row['facts'].get('Kademe')
        same_topic = facts.get('Konu') == row['facts'].get('Konu')
        scored.append((-(shared + 2 * same_topic + 1.5 * same_level), row['route'], row))
    if not scored:
        return ''
    previews = previews_data()
    cards, seen = '', set()
    for _, _, row in sorted(scored, key=lambda x: x[:2]):
        if row['title'] in seen:
            continue
        seen.add(row['title'])
        preview = previews.get(row['id'], {})
        image = preview.get('thumbnail') or (preview.get('previews') or [None])[0]
        if image and not (ROOT / image.lstrip('/')).exists():
            image = None
        if image and image.endswith('.png') and (ROOT / (image.lstrip('/')[:-4] + '.jpg')).exists():
            image = image[:-4] + '.jpg'
        kind = row['facts'].get('Materyal türü') or 'Belge'
        visual = ('<img src="' + E(image) + '" alt="' + E(row['title']) + ' ilk sayfa" loading="lazy">' if image else
                  '<span class="resource-format-tile">' + E(row['facts'].get('Dosya biçimi', '')) + '<small>' + E(kind) + '</small></span>')
        level = row['facts'].get('Kademe', '')
        kicker = ' · '.join([kind] + ([level] if level not in UNKNOWN else []))
        cards += ('<article class="catalog-card"><div class="resource-card-cover">' + visual + '</div><p class="catalog-kicker">'
                  + E(kicker) + '</p><h3><a href="' + E(row['route']) + '">' + E(row['title']) + '</a></h3></article>')
        if len(seen) == limit:
            break
    return ('<section class="resource-editorial" data-resource-related><h2>İlgili kaynaklar</h2><div class="catalog-grid">'
            + cards + '</div></section>')


@lru_cache(maxsize=1)
def previews_data():
    return load('data/resource-previews.json', {})


@lru_cache(maxsize=1)
def slide_counts():
    return {row['id']: row['documentInfo']['slide_count'] for row in load('data/collected-resources.json', [])
            if (row.get('documentInfo') or {}).get('slide_count')}


@lru_cache(maxsize=1)
def manual_notes():
    return load('seo/resource-design-context.json', {}), load('seo/resource-context.json', {})


def hub_link(route, title, facts):
    for text in (facts.get('Konu', ''), title, facts.get('Materyal türü', '')):
        for pattern, target, label in HUBS:
            if re.search(pattern, lower(text)) and target != route:
                return ('<section class="resource-tip"><h2>Konu sayfası</h2><a href="' + target + '">' + label + ' →</a></section>')
    return ''


def drop_hidden_questions(source):
    """Yapısal veride yalnızca sayfada görünen soru-cevaplar kalır (Google FAQ kuralı)."""
    main = re.search(r'<main\b.*?</main>', source, re.S)
    visible = re.sub(r'\s+', ' ', plain(main.group(0))) if main else ''

    def filter_script(match):
        data = json.loads(match.group(1))
        if not isinstance(data, dict) or 'FAQPage' not in match.group(1):
            return match.group(0)
        graph = data['@graph'] if '@graph' in data else [data]
        result = []
        for node in graph:
            if node.get('@type') == 'FAQPage':
                questions = [q for q in node.get('mainEntity', [])
                             if q['name'] in visible and re.sub(r'\s+', ' ', q['acceptedAnswer']['text']) in visible]
                if not questions:
                    continue
                node = {**node, 'mainEntity': questions}
            result.append(node)
        if result == graph:
            return match.group(0)
        if not result:
            return ''
        data = {**data, '@graph': result} if '@graph' in data else result[0]
        return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace('<', '\\u003c') + '</script>'
    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', filter_script, source, flags=re.S)


def set_meta(source, attribute, value):
    return re.sub(r'<meta ' + attribute + r' content="[^"]*">',
                  lambda m: '<meta ' + attribute + ' content="' + E(value, quote=True) + '">', source, count=1)


def clean(source, route, refresh_related=False):
    match = MAIN.search(source)
    if not match or 'http-equiv="refresh"' in source:
        return source
    viewer, body, tail = match.groups()
    facts, title, rid = infobox(source), h1_of(source), resource_id(source)
    lead = None
    original = ORIGINAL.search(body)
    inner = original.group(1) if original else ''
    if original:
        body = body[:original.start()] + body[original.end():]
        found = re.search(r'<p class="catalog-lead">(.*?)</p>', inner, re.S)
        if found and not GENERIC_DESC.search(plain(found.group(1))):
            lead = plain(found.group(1))  # belgeyi okuyarak yazılmış özet
    related = RELATED.search(body)
    kept = []
    notes, versions = manual_notes()
    for section in SECTION.findall(body) + SECTION.findall(inner):
        name = heading(section)
        if 'data-resource-related' in section or 'data-resource-note' in section:
            continue
        if 'data-resource-unique' not in section and GENERIC_HEADING.match(name):
            continue
        if name == 'Hedef kitle ve belge sürümü':
            continue  # aşağıda veri dosyasından yeniden kurulur
        kept.append(section.replace('<section class="catalog-card"', '<section class="resource-editorial"', 1))
    note = ' '.join(x for x in (notes.get(rid), versions.get(rid)) if x)
    if note:
        kept.append('<section class="resource-editorial" data-resource-note><h2>Bu belgeyi seçerken</h2><p>' + E(note) + '</p></section>')
    kept.append(related.group(0) if related and not refresh_related else related_section(route, title, facts))
    source = source[:match.start()] + viewer + ''.join(kept) + tail + source[match.end():]

    slides = slide_counts().get(rid)
    if slides and not facts.get('Belge uzunluğu'):
        facts = {**facts, 'Sunum uzunluğu': str(slides) + ' slayt'}
    text = summary(facts)
    current = LEAD.search(source)
    if current and (lead or GENERIC_LEAD.search(plain(current.group(0)))):
        source = LEAD.sub(lambda m: '<p class="resource-lead">' + E(lead or text) + '</p>', source, count=1)
    description = re.search(r'<meta name="description" content="([^"]*)">', source)
    if description and GENERIC_DESC.search(html.unescape(description.group(1))):
        value = title + ': ' + text
        for attribute in ('name="description"', 'property="og:description"'):
            source = set_meta(source, attribute, value)

    source = TIP.sub(lambda m: hub_link(route, title, facts) if '?q=' in m.group(0) or '<h2>Konu sayfası</h2>' in m.group(0) else m.group(0), source, count=1)
    # "Belirtilmiyor" bilgisi okura bir şey söylemez.
    source = re.sub(r'<dt>Kademe</dt><dd>(?:Belirtilmiyor|Belirtilmemiş)?</dd>', '', source)
    source = re.sub(r'(<div class="resource-badges">.*?</div>)',
                    lambda m: re.sub(r'<span>(?:Belirtilmiyor|Belirtilmemiş)?</span>', '', m.group(1)), source, count=1, flags=re.S)
    return drop_hidden_questions(source)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--refresh-related', action='store_true')
    args = parser.parse_args()
    total, changed = 0, []
    for path in sorted((ROOT / 'kutuphane').glob('*/index.html')):
        source = path.read_text(encoding='utf-8')
        if 'class="resource-sidebar"' not in source:
            continue
        total += 1
        result = clean(source, '/' + str(path.parent.relative_to(ROOT)) + '/', args.refresh_related)
        if result != source:
            changed.append(path)
            if not args.check:
                path.write_text(result, encoding='utf-8')
    print(json.dumps({'pages': total, 'changed': len(changed)}))
    if args.check and changed:
        raise SystemExit('Kalıp metin geri gelmiş; python scripts/library_page_cleanup.py çalıştırın: '
                         + ', '.join(str(p.relative_to(ROOT)) for p in changed[:10]))


if __name__ == '__main__':
    main()
