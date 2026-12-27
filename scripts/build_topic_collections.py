"""Konu koleksiyon sayfaları: /materyaller/<konu>/ (sınır koyma, otokontrol, selamlaşma ...).

Seçki ve kullanım metinleri seo/topic-collections.json dosyasında elle yazılır; belge
listesi yayımlanmış kütüphane sayfalarındaki bilgilerden üretilir.

Kullanım: python scripts/build_topic_collections.py [--check]
"""
import json
import re
import sys
from html import escape as E, unescape
from pathlib import Path
from xml.etree import ElementTree as ET

from sitemap_tools import TAG, eligible_outputs, read_urlset

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://pdrkampus.com'
LEVELS = [('okul-oncesi-ilkokul', 'Okul öncesi ve ilkokul'), ('ortaokul', 'Ortaokul'), ('lise', 'Lise'),
          ('ortaokul-lise', 'Ortaokul ve lise ortak'), ('genel', 'Bütün kademeler ve kademesi yazmayanlar')]
AUDIENCES = ['Öğrenci ve sınıf', 'Veli', 'Öğretmen']
KINDS = [('Sunum', r'sunu'), ('Broşür', r'broş|brosür|kitapçığı · veli'), ('Pano ve afiş', r'pano|afiş|infografik'),
         ('Etkinlik', r'etkinli|hik[âa]ye|masal|modül|kart'), ('Anket ve form', r'anket|kontrol listesi|\bform'),
         ('Yıllık plan', r'yıllık plan|çerçeve plan|takvim'), ('Bülten', r'bülten|dergi')]


def lower(text):
    return text.replace('I', 'ı').replace('İ', 'i').lower().replace('\u0307', '')


def plain(markup):
    return re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>', '', markup))).strip()


def level_of(facts, title):
    text = lower(facts.get('Kademe', '') + ' ' + title)
    young = bool(re.search(r'okul ?öncesi|okulöncesi|anaokul|ilkokul|[1-4]\. sınıf', text))
    middle = bool(re.search(r'ortaokul|[5-8]\. sınıf', text))
    high = bool(re.search(r'\blise|ortaöğretim|(9|10|11|12)\. sınıf', text))
    if (young and (middle or high)) or not (young or middle or high):
        return 'genel'
    if young:
        return 'okul-oncesi-ilkokul'
    return 'ortaokul-lise' if middle and high else 'ortaokul' if middle else 'lise'


def audience_of(facts, title):
    text = lower(title)
    teacher, parent = 'öğretmen' in text, bool(re.search(r'veli|ebeveyn|aile', text))
    if teacher and parent:
        return 'Veli'
    if teacher or facts.get('Hedef kitle') == 'Öğretmenler':
        return 'Öğretmen'
    return 'Veli' if parent or facts.get('Hedef kitle') == 'Veliler' else 'Öğrenci ve sınıf'


def kind_of(facts, title):
    for text in (lower(title), lower(facts.get('Materyal türü', ''))):
        for label, pattern in KINDS:
            if re.search(pattern, text):
                return label
    return 'Rehber ve diğer'


def library():
    previews = json.loads((ROOT / 'data/resource-previews.json').read_text(encoding='utf-8'))
    rows = []
    for path in sorted((ROOT / 'kutuphane').glob('*/index.html')):
        source = path.read_text(encoding='utf-8')
        if 'class="resource-sidebar"' not in source or '"unavailable": true' in source:
            continue
        box = re.search(r'<section class="resource-infobox">.*?</section>', source, re.S).group(0)
        facts = {plain(k): plain(v) for k, v in re.findall(r'<dt>(.*?)</dt><dd>(.*?)</dd>', box, re.S)}
        title = plain(re.search(r'<h1[^>]*>(.*?)</h1>', source, re.S).group(1))
        ident = re.search(r'\{"id": ?"([^"]+)"', source)
        own = previews.get(ident.group(1), {}) if ident else {}
        # Yalnızca belgenin kendi kapağı; sayfadaki ilk görsel ilgili kaynağa ait olabilir.
        cover = own.get('thumbnail') or next(iter(own.get('previews') or []), None)
        rows.append({'page': path.parent.name, 'title': title, 'facts': facts, 'level': level_of(facts, title),
                     'audience': audience_of(facts, title), 'kind': kind_of(facts, title),
                     'read': 'data-resource-unique' in source, 'open': 'content="noindex' not in source,
                     'cover': cover if isinstance(cover, str) and (ROOT / cover.lstrip('/')).is_file() else None})
    return rows


def members(config, rows):
    picks = {p['page'] for p in config['picks']}
    chosen, seen = [], set()
    for row in sorted(rows, key=lambda r: (not r['open'], r['page'])):
        text = lower(row['title'])
        if row['page'] not in picks:
            if not re.search(config['match'], text) or (config['exclude'] and re.search(config['exclude'], text)):
                continue
            # Adı aynı onlarca dosyanın olduğu konularda künyesi belirsiz kayıtlar listeye girmez.
            if config.get('strict') and not row['open'] and row['level'] == 'genel' and row['audience'] == 'Öğrenci ve sınıf':
                continue
        key = (re.sub(r'\W+', '', text), row['facts'].get('Kaynak kurum'), row['facts'].get('Belge uzunluğu'))
        if key in seen and row['page'] not in picks:
            continue
        seen.add(key)
        chosen.append(row)
    return chosen


def kind_label(row):
    return row['kind'] if row['kind'] != 'Rehber ve diğer' else row['facts'].get('Materyal türü') or 'Belge'


def row_html(row):
    facts = row['facts']
    meta = [kind_label(row), facts.get('Dosya biçimi'), facts.get('Belge uzunluğu'), facts.get('Kaynak kurum')]
    note = ' <span class="collection-read">İçeriği özetlendi</span>' if row['read'] else ''
    return ('<li><a href="/kutuphane/' + row['page'] + '/">' + E(row['title']) + '</a>' + note
            + '<small>' + E(' · '.join(m for m in meta if m)) + '</small></li>')


def pick_html(row, why):
    cover = ('<img src="' + E(row['cover'], quote=True) + '" alt="' + E(row['title'], quote=True)
             + ' ilk sayfa" loading="lazy" decoding="async">') if row['cover'] else ''
    facts = row['facts']
    badge = ' · '.join(x for x in [facts.get('Kademe'), kind_label(row), facts.get('Belge uzunluğu')] if x)
    return ('<article class="catalog-card collection-pick">' + cover + '<div><p class="catalog-kicker">' + E(badge)
            + '</p><h3><a href="/kutuphane/' + row['page'] + '/">' + E(row['title']) + '</a></h3><p>' + E(why)
            + '</p></div></article>')


def table_html(rows):
    kinds = [k for k in [label for label, _ in KINDS] + ['Rehber ve diğer'] if any(r['kind'] == k for r in rows)]
    head = ''.join('<th scope="col">' + E(k) + '</th>' for k in kinds)
    body = ''
    for slug, label in LEVELS:
        group = [r for r in rows if r['level'] == slug]
        if group:
            body += ('<tr><th scope="row"><a href="#' + slug + '">' + E(label) + '</a></th>'
                     + ''.join('<td>' + (str(sum(r['kind'] == k for r in group)) if any(r['kind'] == k for r in group) else '–')
                               + '</td>' for k in kinds) + '</tr>')
    return ('<div class="collection-table" tabindex="0" role="region" aria-label="Kademe ve türe göre belge sayısı"><table><thead><tr>'
            '<th scope="col">Kademe</th>' + head + '</tr></thead><tbody>' + body + '</tbody></table></div>')


def list_html(rows):
    order = {k: i for i, k in enumerate([label for label, _ in KINDS] + ['Rehber ve diğer'])}
    result = ''
    for slug, label in LEVELS:
        group = [r for r in rows if r['level'] == slug]
        if not group:
            continue
        result += '<section class="collection-level" id="' + slug + '"><h3>' + E(label) + '</h3>'
        for audience in AUDIENCES:
            part = sorted((r for r in group if r['audience'] == audience), key=lambda r: (order[r['kind']], not r['read'], lower(r['title'])))
            if part:
                result += '<h4>' + audience + '</h4><ul class="collection-list">' + ''.join(map(row_html, part)) + '</ul>'
        result += '</section>'
    return result


def build():
    data = json.loads((ROOT / 'seo/topic-collections.json').read_text(encoding='utf-8'))
    shell = (ROOT / 'materyaller/sunumlar/index.html').read_text(encoding='utf-8')
    header = re.search(r'<header.*?</header>.*?</nav>', shell, re.S).group()
    footer = re.search(r'<footer.*?</footer>', shell, re.S).group()
    rows = library()
    by_page = {r['page']: r for r in rows}
    outputs = {}
    for slug, c in data['collections'].items():
        missing = [p['page'] for p in c['picks'] if p['page'] not in by_page]
        if missing:
            raise SystemExit(slug + ': seçkideki sayfa yok: ' + ', '.join(missing))
        chosen = members(c, rows)
        url = BASE + '/materyaller/' + slug + '/'
        related = ''.join('<li><a href="/materyaller/' + s + '/">' + E(data['collections'][s]['name']) + ' materyalleri</a></li>' for s in c['related'])
        related += ''.join('<li><a href="' + u + '">' + E(t) + '</a></li>' for u, t in c['guides'])
        body = ('<nav class="catalog-kicker" aria-label="İçerik yolu"><a href="/">Ana sayfa</a> / <a href="/kutuphane.html">Kütüphane</a> / ' + E(c['name']) + '</nav>'
                '<section class="collection-hero"><div><h1>' + E(c['h1']) + '</h1>' + ''.join('<p>' + E(p) + '</p>' for p in c['intro'])
                + '<p class="collection-jump"><a href="#secki">Okuyup seçtiklerimiz</a><a href="#tum-belgeler">Tüm belgeler (' + str(len(chosen)) + ')</a></p></div>'
                '<img src="/assets/campus-' + c['art'] + '.webp" alt="" width="300" height="200" decoding="async"></section>'
                '<section id="secki"><h2>Okuyup seçtiklerimiz</h2><div class="catalog-grid collection-picks">'
                + ''.join(pick_html(by_page[p['page']], p['why']) for p in c['picks']) + '</div></section>'
                '<section class="collection-text"><h2>' + E(c['plan']['h']) + '</h2><ol>' + ''.join('<li>' + E(x) + '</li>' for x in c['plan']['items']) + '</ol></section>'
                '<section class="collection-text"><h2>' + E(c['care']['h']) + '</h2>' + ''.join('<p>' + E(x) + '</p>' for x in c['care']['p']) + '</section>'
                '<section id="tum-belgeler"><h2>Tüm belgeler</h2>' + table_html(chosen) + list_html(chosen) + '</section>'
                '<section class="collection-text"><h2>İlgili sayfalar</h2><ul>' + related + '</ul></section>'
                '<p class="collection-note">Belgeler, yayımlayan kurumlara aittir. Seçki ve kullanım notlarını PDR Kampüs hazırladı. Son güncelleme: <time datetime="' + data['updated'] + '">'
                + data['updated_text'] + '</time>.</p>')
        schema = {'@context': 'https://schema.org', '@graph': [
            {'@type': 'CollectionPage', '@id': url + '#page', 'url': url, 'name': c['h1'], 'description': c['description'], 'inLanguage': 'tr',
             'dateModified': data['updated'], 'isPartOf': {'@type': 'WebSite', '@id': BASE + '/#website', 'name': 'PDR Kampüs', 'url': BASE + '/'},
             'mainEntity': {'@type': 'ItemList', 'numberOfItems': len(c['picks']), 'itemListElement': [
                 {'@type': 'ListItem', 'position': i, 'name': by_page[p['page']]['title'], 'url': BASE + '/kutuphane/' + p['page'] + '/'} for i, p in enumerate(c['picks'], 1)]}},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Ana sayfa', 'item': BASE + '/'},
                {'@type': 'ListItem', 'position': 2, 'name': 'Kütüphane', 'item': BASE + '/kutuphane.html'},
                {'@type': 'ListItem', 'position': 3, 'name': c['name'], 'item': url}]}]}
        title, desc = E(c['h1']) + ' | PDR Kampüs', E(c['description'], quote=True)
        outputs['materyaller/' + slug + '/index.html'] = (
            '<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + title
            + '</title><meta name="description" content="' + desc + '"><meta name="robots" content="index,follow,max-image-preview:large"><link rel="canonical" href="' + url
            + '"><meta property="og:type" content="website"><meta property="og:url" content="' + url + '"><meta property="og:title" content="' + title
            + '"><meta property="og:description" content="' + desc + '"><meta property="og:image" content="' + BASE + '/assets/campus-' + c['art'] + '.webp">'
            '<link rel="stylesheet" href="/src/style.css"><link rel="stylesheet" href="/src/shell-refresh.css?v=20261009-1"><link rel="stylesheet" href="/src/design-system.css">'
            '<link rel="stylesheet" href="/src/resource-catalog.css"><link rel="stylesheet" href="/src/topic-collections.css?v=20261227-1">'
            '<script type="application/ld+json">' + json.dumps(schema, ensure_ascii=False).replace('<', '\\u003c') + '</script></head>'
            '<body id="top" data-topic-collection="' + slug + '">' + header + '<main class="catalog-shell collection">' + body + '</main>' + footer
            + '<script type="module" src="/src/menu.js?v=20261005-2"></script></body></html>\n')
    urlset = read_urlset(ROOT).getroot()
    present = {n.findtext(TAG + 'loc') for n in urlset}
    for name in list(outputs):
        url = BASE + '/' + name[:-len('index.html')]
        if url not in present:
            ET.SubElement(ET.SubElement(urlset, TAG + 'url'), TAG + 'loc').text = url
    outputs.update(eligible_outputs(ROOT, urlset, outputs)[0])
    return outputs


def main():
    outputs = build()
    for name, content in outputs.items():
        path = ROOT / name
        if '--check' in sys.argv:
            if not path.is_file() or path.read_text(encoding='utf-8') != content:
                raise SystemExit('Yeniden üretin: python scripts/build_topic_collections.py (' + name + ')')
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding='utf-8')
    print('Konu koleksiyonu:', sum(n.endswith('.html') for n in outputs), 'sayfa')


if __name__ == '__main__':
    main()
