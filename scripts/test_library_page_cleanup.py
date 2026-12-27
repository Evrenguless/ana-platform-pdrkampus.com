"""library_page_cleanup: kalıp metin geri gelmemeli, belgeye özel metin korunmalı."""
import json
import re
import unittest
from pathlib import Path

import library_page_cleanup as cleanup

ROOT = Path(__file__).resolve().parents[1]


class HiddenQuestions(unittest.TestCase):
    PAGE = '<script type="application/ld+json">%s</script><main><h2>Kim doldurur?</h2><p>Öğretmen.</p></main>'

    def page(self, *questions):
        entity = [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in questions]
        return self.PAGE % json.dumps({'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': entity}, ensure_ascii=False)

    def test_visible_question_is_kept(self):
        page = self.page(('Kim doldurur?', 'Öğretmen.'))
        self.assertEqual(cleanup.drop_hidden_questions(page), page)

    def test_hidden_question_is_removed(self):
        self.assertNotIn('ld+json', cleanup.drop_hidden_questions(self.page(('Görünmeyen soru?', 'Yanıt.'))))

    def test_only_hidden_question_is_removed(self):
        result = cleanup.drop_hidden_questions(self.page(('Kim doldurur?', 'Öğretmen.'), ('Görünmeyen soru?', 'Yanıt.')))
        self.assertIn('Kim doldurur?', result.split('<main>')[0])
        self.assertNotIn('Görünmeyen', result)


class PublishedPages(unittest.TestCase):
    def test_unique_sections_survive_cleanup(self):
        data = json.loads((ROOT / 'seo/resource-unique-content.json').read_text(encoding='utf-8'))
        for route in data['pages']:
            source = (ROOT / route / 'index.html').read_text(encoding='utf-8')
            result = cleanup.clean(source, '/' + route + '/')
            self.assertEqual(result, source, route)
            self.assertIn('data-resource-unique', result, route)

    def test_related_links_exist(self):
        for path in list((ROOT / 'kutuphane').glob('*/index.html'))[:400]:
            block = re.search(r'<section[^>]*data-resource-related.*?</section>', path.read_text(encoding='utf-8'), re.S)
            for href in re.findall(r'href="(/[^"#?]*)"', block.group(0) if block else ''):
                self.assertTrue((ROOT / href.strip('/') / 'index.html').exists(), href)


if __name__ == '__main__':
    unittest.main()
