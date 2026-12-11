#!/usr/bin/env python3
"""Özgün içerik: en çok gösterim alan kütüphane sayfalarına belgeye özel metin.

Search Console (Kasım-Aralık 2026) en çok gösterim alan kütüphane sayfalarının
metninin büyük kısmının sayfalar arasında ortak şablon olduğunu gösterdi. Bu
betik seo/resource-unique-content.json'daki metinleri uygular:

  * pages: ortak "… hakkında", "… nasıl kullanılır?" ve "Kaynağı kullanmadan
    önce" bloklarını kaldırır; yerine belgenin kendisinden yazılmış bölümü ve
    sayfa açıklamasını (description, og:description) koyar.
  * duplicates: aynı resmî formun ikinci kayıtlarına ana sayfaya giden bir not
    ekler. Bu sayfalar seo/index-allowlist.txt'den çıkarıldığı için
    scripts/apply_index_policy.py onları noindex,follow yapar.

İdempotenttir. Kullanım: python scripts/apply_resource_unique_content.py [--check]
"""
import argparse
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'seo/resource-unique-content.json'
E = html.escape

GENERIC_EDITORIAL = re.compile(
    r'<section class="resource-editorial"><h2>[^<]*(?:hakkında|nasıl kullanılır\?)</h2>.*?</section>', re.S)
UNIQUE = re.compile(r'<section class="resource-editorial" data-resource-unique>.*?</section>', re.S)
BEFORE_USE = re.compile(r'<section class="catalog-card"><h2>Kaynağı kullanmadan önce</h2>.*?</section>', re.S)
DUPLICATE_NOTE = re.compile(r'<p class="resource-lead resource-duplicate" data-resource-duplicate>.*?</p>', re.S)


def block_html(block):
    if 'h3' in block:
        return '<h3>' + E(block['h3']) + '</h3>'
    if 'p' in block:
        lead = '<strong>' + E(block['lead']) + '</strong> ' if block.get('lead') else ''
        return '<p>' + lead + E(block['p']) + '</p>'
    if 'ul' in block:
        return '<ul>' + ''.join('<li>' + E(item) + '</li>' for item in block['ul']) + '</ul>'
    if 'table' in block:
        # İki sütunlu tablolar mobilde de okunabilsin diye terim + açıklama listesi olarak verilir.
        rows = block['table'][1:]
        return '<ul>' + ''.join('<li><strong>' + E(term) + ':</strong> ' + E(text) + '</li>' for term, text in rows) + '</ul>'
    raise ValueError('Bilinmeyen blok: ' + json.dumps(block, ensure_ascii=False))


def section_html(entry):
    return ('<section class="resource-editorial" data-resource-unique><h2>' + E(entry['heading']) + '</h2>'
            + ''.join(block_html(b) for b in entry['blocks']) + '</section>')


def set_meta(source, attribute, value):
    pattern = re.compile(r'<meta ' + attribute + r' content="[^"]*">')
    if not pattern.search(source):
        raise ValueError('Eksik meta etiketi: ' + attribute)
    return pattern.sub(lambda m: '<meta ' + attribute + ' content="' + E(value, quote=True) + '">', source, count=1)


def apply_page(source, entry):
    source = UNIQUE.sub('', source)
    source = GENERIC_EDITORIAL.sub('', source)
    source = BEFORE_USE.sub('', source)
    viewer = re.search(r'<section class="resource-viewer".*?</section>', source, re.S)
    if not viewer:
        raise ValueError('Belge önizlemesi bölümü bulunamadı')
    source = source[:viewer.end()] + section_html(entry) + source[viewer.end():]
    for attribute in ('name="description"', 'property="og:description"'):
        source = set_meta(source, attribute, entry['description'])
    return source


def apply_duplicate(source, main_route, main_title):
    source = DUPLICATE_NOTE.sub('', source)
    note = ('<p class="resource-lead resource-duplicate" data-resource-duplicate>Bu kayıt aynı resmî formun başka bir '
            'kopyasıdır. Formun içeriği ve kullanımıyla ilgili ayrıntılı açıklama <a href="/' + main_route + '/">'
            + E(main_title) + '</a> sayfasındadır.</p>')
    lead = re.search(r'<p class="resource-lead">.*?</p>', source, re.S)
    if not lead:
        raise ValueError('Sayfa girişi bulunamadı')
    return source[:lead.end()] + note + source[lead.end():]


def h1_of(source):
    match = re.search(r'<h1>(.*?)</h1>', source, re.S)
    return html.unescape(re.sub(r'<[^>]+>', '', match.group(1))).strip()


def outputs():
    data = json.loads(DATA.read_text(encoding='utf-8'))
    result = {}
    for route, entry in data['pages'].items():
        path = ROOT / route / 'index.html'
        result[path] = apply_page(path.read_text(encoding='utf-8'), entry)
    for route, entry in data['duplicates'].items():
        path = ROOT / route / 'index.html'
        main_title = h1_of((ROOT / entry['main'] / 'index.html').read_text(encoding='utf-8'))
        result[path] = apply_duplicate(path.read_text(encoding='utf-8'), entry['main'], main_title)
    allow = {line.strip().strip('/') for line in (ROOT / 'seo/index-allowlist.txt').read_text(encoding='utf-8').splitlines()}
    listed = [route for route in data['noindex'] if route in allow]
    if listed:
        raise SystemExit('Dizinden çıkarılacak sayfalar hâlâ seo/index-allowlist.txt içinde: ' + ', '.join(listed))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    changed = []
    for path, content in outputs().items():
        if path.read_text(encoding='utf-8') != content:
            changed.append(str(path.relative_to(ROOT)))
            if not args.check:
                path.write_text(content, encoding='utf-8')
    print(json.dumps({'pages': len(outputs()), 'changed': len(changed)}, ensure_ascii=False))
    if args.check and changed:
        raise SystemExit('Özgün içerik uygulanmamış; python scripts/apply_resource_unique_content.py çalıştırın: '
                         + ', '.join(changed))


if __name__ == '__main__':
    main()
