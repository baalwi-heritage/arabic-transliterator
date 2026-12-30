"""Every example in examples.json and every basmalah in the README must come out exactly as written."""
import json
import os
import re
import unittest

from arabic_transliterator import list_systems, transliterate

HERE = os.path.dirname(os.path.abspath(__file__))
BASMALAH = 'بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ'


class TestExamples(unittest.TestCase):

    def test_examples(self):
        with open(os.path.join(HERE, 'examples.json'), encoding='utf-8') as f:
            examples = json.load(f)
        self.assertEqual({e['system'] for e in examples}, set(list_systems()))
        for e in examples:
            with self.subTest(system=e['system'], arabic=e['arabic']):
                self.assertEqual(transliterate(e['arabic'], e['system']), e['latin'])

    def test_readme(self):
        with open(os.path.join(HERE, '..', 'README.md'), encoding='utf-8') as f:
            text = f.read()
        rows = re.findall(r'^\| `([\w-]+)` \| [^|]+ \| ([^|]+) \| \[', text, re.M)
        self.assertEqual([r[0] for r in rows], list(list_systems()))
        for system, latin in rows:
            with self.subTest(system=system):
                self.assertEqual(transliterate(BASMALAH, system), latin.strip())
        arabic, system, latin = re.search(r"transliterate\('(.+?)', '([\w-]+)'\)\n# '(.+)'", text).groups()
        self.assertEqual(transliterate(arabic, system), latin)

    def test_basic_behaviour(self):
        for system in list_systems():
            with self.subTest(system=system):
                self.assertEqual(transliterate('', system), '')
                self.assertEqual(transliterate('مِنْ\n\nمِنْ', system).split('\n')[1], '')
                self.assertEqual(transliterate(BASMALAH, system), transliterate(BASMALAH, system))

    def test_unknown_system(self):
        with self.assertRaises(ValueError):
            transliterate('سَلَام', 'unknown')


if __name__ == '__main__':
    unittest.main()
