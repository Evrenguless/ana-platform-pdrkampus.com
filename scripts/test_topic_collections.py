"""build_topic_collections: sınıflandırma, seçki ve kapak görseli kuralları."""
import json
import re
import unittest
from pathlib import Path

import build_topic_collections as tc

ROOT = Path(__file__).resolve().parents[1]


class Classification(unittest.TestCase):
    def test_level(self):
        self.assertEqual(tc.level_of({'Kademe': 'Ortaokul / Lise'}, 'Sunum'), 'ortaokul-lise')
        self.assertEqual(tc.level_of({}, 'SINIR KOYMA ANAOKUL VELİ SUNUMU'), 'okul-oncesi-ilkokul')
        self.assertEqual(tc.level_of({}, 'Zaman Yönetimi'), 'genel')

    def test_audience(self):
        self.assertEqual(tc.audience_of({}, 'Sınır Koyma · Lise Veli Broşürü'), 'Veli')
        self.assertEqual(tc.audience_of({'Hedef kitle': 'Öğretmenler'}, 'Rehber'), 'Öğretmen')


class PublishedPages(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / 'seo/topic-collections.json').read_text(encoding='utf-8'))['collections']
        self.previews = json.loads((ROOT / 'data/resource-previews.json').read_text(encoding='utf-8'))

    def test_pages(self):
        for slug, config in self.data.items():
            source = (ROOT / 'materyaller' / slug / 'index.html').read_text(encoding='utf-8')
            with self.subTest(slug):
                self.assertGreaterEqual(len(config['picks']), 5)
                self.assertNotIn('?q=', source.split('<main')[1].split('</main>')[0])
                for page in set(re.findall(r'href="/kutuphane/([^"/]+)/"', source)):
                    self.assertTrue((ROOT / 'kutuphane' / page / 'index.html').is_file(), page)

    def test_cover_belongs_to_document(self):
        for slug in self.data:
            source = (ROOT / 'materyaller' / slug / 'index.html').read_text(encoding='utf-8')
            for card in re.findall(r'<article class="catalog-card collection-pick">(.*?)</article>', source, re.S):
                image, page = re.search(r'<img src="([^"]+)"', card), re.search(r'/kutuphane/([^"/]+)/', card).group(1)
                if image:
                    ident = re.search(r'\{"id": ?"([^"]+)"', (ROOT / 'kutuphane' / page / 'index.html').read_text(encoding='utf-8')).group(1)
                    self.assertIn(image.group(1), json.dumps(self.previews[ident], ensure_ascii=False), page)


if __name__ == '__main__':
    unittest.main()
