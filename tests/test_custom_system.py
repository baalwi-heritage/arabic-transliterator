"""A complete custom system made of a letter table and switches, without touching the engine."""
import unittest

from arabic_transliterator.arabic_constants import ALIF, YA, WAW, ALIF_MAQSU, ALIF_MAD
from arabic_transliterator.systems.base import BaseSystem


class ExampleSystem(BaseSystem):
    system_id = 'example'
    display_name = 'Example (test)'

    CONSONANTS = {
        'ب': 'b', 'ت': 't', 'ث': 'th', 'ج': 'j', 'ح': 'h', 'خ': 'kh', 'د': 'd', 'ذ': 'dh',
        'ر': 'r', 'ز': 'z', 'س': 's', 'ش': 'sh', 'ص': 's', 'ض': 'd', 'ط': 't', 'ظ': 'z',
        'ع': "'", 'غ': 'gh', 'ف': 'f', 'ق': 'q', 'ك': 'k', 'ل': 'l', 'م': 'm', 'ن': 'n',
        'و': 'w', 'ه': 'h', 'ء': "'", 'ي': 'y', 'ة': 'h',
    }
    TWO_CHAR = {'th', 'kh', 'dh', 'sh', 'gh'}
    MAD = {('a', ALIF): 'aa', ('a', ALIF_MAQSU): 'aa', ('a', ALIF_MAD): 'aa', ('i', YA): 'ii', ('u', WAW): 'uu'}
    LONG_VOWELS = ('aa', 'ii', 'uu')
    DIFTONG_WAW = 'aw'
    DIFTONG_YA = 'ay'

    # Switches: academic style
    ALIF_LAM_HYPHEN = True
    SYAMSIYAH_ASSIMILATION = False
    PREFIX_SEP = '-'
    PARTICLE_SPLIT = frozenset({'bi', 'li', 'fa'})
    TANWIN_WRITTEN = False
    TAJWID_CROSS = False
    MAD_GUGUR = False
    CAPITALIZE_ARTICLE = False
    ALIF_WASHAL_ELISION = False
    JALALAH_MERGE_WORD = False
    BISMILLAH_MERGE = True


class ExampleSystemElision(ExampleSystem):
    """Another combination: no assimilation to sun letters, but hamzat al-waṣl is dropped."""
    ALIF_WASHAL_ELISION = True
    JALALAH_MERGE_WORD = True


S = ExampleSystem()


class TestExampleSystem(unittest.TestCase):

    def test_ordinary_text(self):
        self.assertEqual(S.transliterate('بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ'), 'Bismillaahi al-rahmaani al-rahiim')
        self.assertEqual(S.transliterate('بِرَحْمَتِكَ يَا أَرْحَمَ الرَّاحِمِينَ'), "Bi-rahmatika yaa arhama al-raahimiin")

    def test_switches_are_used(self):
        # TANWIN_WRITTEN = False, TAJWID_CROSS = False: «kitaabu mubiin» (not «kitaabum mubiin»)
        self.assertEqual(S.transliterate('كِتَابٌ مُبِينٌ'), 'Kitaabu mubiin')
        # PARTICLE_SPLIT + PREFIX_SEP
        self.assertEqual(S.transliterate('فَزَادَهُمُ اللَّهُ'), 'Fa-zaadahumu allaah')

    def test_quranic_spelling(self):
        # Madinah and Indonesian Qur'an spelling are decoded automatically
        self.assertEqual(S.transliterate('ٱلۡحَمۡدُ لِلَّهِ رَبِّ ٱلۡعَٰلَمِينَ'), "al-Hamdu lillaahi rabbi al-'aalamiin")
        self.assertEqual(S.transliterate('اُولٰۤىِٕكَ عَلٰى هُدًى'), "Ulaa'ika 'alaa hudaa")

    def test_switches_can_be_combined(self):
        self.assertEqual(ExampleSystemElision().transliterate('بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ'),
                         'Bismillaahil-rahmaanil-rahiim')

    def test_deterministic(self):
        text = 'وَمَا أَرْسَلْنَاكَ إِلَّا رَحْمَةً لِلْعَالَمِينَ'
        self.assertEqual({S.transliterate(text) for _ in range(5)}, {S.transliterate(text)})


if __name__ == '__main__':
    unittest.main()
