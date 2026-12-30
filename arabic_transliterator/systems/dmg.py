"""DMG (Deutsche Morgenländische Gesellschaft): 1935 memorandum and 2025 supplement; "§" refers to the supplement.

Profile: https://doi.org/10.5281/zenodo.25660116
"""

import re
from arabic_transliterator.arabic_constants import ALIF, YA, WAW
from arabic_transliterator.systems.base import BaseSystem

# DMG uses the same characters as IJMES for ‘ayn and hamzah:
# ʿ (U+02BF) = MODIFIER LETTER LEFT HALF RING → ع
# ʾ (U+02BE) = MODIFIER LETTER RIGHT HALF RING → ء
AIN    = '\u02bf'   # ʿ
HAMZAH = '\u02be'   # ʾ


class GermanDMG(BaseSystem):

    system_id    = 'dmg'
    display_name = 'DMG'

    # -------------------------------------------------------------------------
    # CONSONANT TABLE — DIN 31635 / DMG Denkschrift
    # Main principle: one Latin letter for each Arabic letter, no digraphs.
    # -------------------------------------------------------------------------
    CONSONANTS = {
        'ب': 'b',    'ت': 't',    'ث': 'ṯ',   'ج': 'ǧ',
        'ح': 'ḥ',    'خ': 'ḫ',   'د': 'd',    'ذ': 'ḏ',
        'ر': 'r',    'ز': 'z',    'س': 's',    'ش': 'š',
        'ص': 'ṣ',    'ض': 'ḍ',    'ط': 'ṭ',    'ظ': 'ẓ',
        'ع': AIN,    'غ': 'ġ',   'ف': 'f',    'ق': 'q',
        'ك': 'k',    'ل': 'l',    'م': 'm',    'ن': 'n',
        'و': 'w',    'ه': 'h',    'ء': HAMZAH, 'ي': 'y',
        'ة': 'h',    # fallback; tāʾ marbūṭa is handled in post_process
    }

    # DMG has no digraphs, so TWO_CHAR is empty
    TWO_CHAR = set()

    # -------------------------------------------------------------------------
    # LONG VOWELS — macron, as in IJMES and ALA-LC
    # -------------------------------------------------------------------------
    MAD = {
        ('a', ALIF): 'ā', ('a', '\u0649'): 'ā', ('a', '\u0622'): 'ā',
        ('i', YA):   'ī',
        ('u', WAW):  'ū',
    }

    LONG_VOWELS = ('ā', 'ī', 'ū')

    # Diphthongs: aw/ay (Supplement; the Denkschrift has au/ai)
    DIFTONG_WAW = 'aw'
    DIFTONG_YA  = 'ay'

    # -------------------------------------------------------------------------
    # SWITCHES
    # -------------------------------------------------------------------------
    ALIF_LAM_HYPHEN        = True   # al- with a hyphen (Denkschrift III,3)
    LPMQ_WAQF_BRACKET      = False
    CAPITALIZE_FIRST       = True
    AMBIG_SEP              = False  # No digraphs, so no separator is needed

    # DMG ASSIMILATES to sun letters: aš-šams, ar-Rāzī, unlike ALA-LC and IJMES
    SYAMSIYAH_ASSIMILATION = True

    # Hamzat al-waṣl is not written, not even with an apostrophe (Supplement)
    ALIF_WASHAL_ELISION    = True

    # Supplement §7: the article and one-letter particles always take a hyphen (bi-l-bayt, wa-li-ṣ-ṣadīq); §8:
    # li-llāhi (not lillāhi)
    PREFIX_SEP             = '-'
    JALALAH_PREFIX_SEP     = '-'
    CAPITALIZE_ARTICLE     = False  # the article is always lower case (Ibn Abī d-Dunyā)

    INITIAL_HAMZA_WRITTEN  = True   # §1: ʾislām, al-ʾislām, ʾīwān
    WASHAL_SPACED          = True   # §2/§11: fī l-ġurfa, bi-smi llāhi r-raḥmāni
    NISBA_TA_LONG          = True   # §6: al-ḥanafīya, nubūwa, qūwa
    NO_DIGRAPH_SEP         = True   # no digraphs → no separator needed (Adham)
    TANWIN_WRITTEN         = False  # DIN 31635: «nunation is ignored»
    TAJWID_CROSS           = False  # no idghām/iqlāb/ikhfā’
    MAD_GUGUR              = False  # long vowels are not shortened (mad ṣilah is KEPT: Supplement §3 bihī, kitābuhū)
    PARTICLE_SPLIT = frozenset({'bi', 'li', 'fa'})   # Supplement §7: one-letter particles always take a hyphen
    IMALAH_VOWEL           = 'ǟ'    # maǧrǟhā (Denkschrift 1935 p. 11, QS 11:41; only when marked with ۪)
    IBN_SEPARATE           = True   # ibn as a full word: Supplement §1 «Ibn Abī d-Dunyā»; Hildebrandt 2009, MLU
                                    # Halle 2012 «ʿAlī ibn Abī Ṭālib»

    def pre_decode(self, text: str) -> str:
        # بِسْمِ = bi- + (i)smi, the hamzat al-waṣl is not written (Supplement §11: bi-smi llāhi)
        text = re.sub('(?<![\u0600-\u06FF])\u0628\u0650?\u0633(?=[\u0652\u06E1]?\u0645)',
                      '\u0628\u0650 \u0627\u0633', text)
        return text


    # =========================================================================
    # OVERRIDE: post_process
    # Masculine nisba in pause → -ī (not -iyy)
    # =========================================================================
    def post_process(self, result: str, unit_text: str,
                     is_final: bool, has_punct: bool) -> str:
        # Final masculine nisba: iyy at the end of a word → ī, e.g. al-ʿarabiyy → al-ʿarabī
        result = re.sub(r'iyy(\s|$)', lambda m: 'ī' + m.group(1), result)
        # Doubled wāw at the end of a word: ʿadūw. Yāʾ (nabīy) cannot be told apart from the nisba ʿarabī in
        # writing (known limit)
        result = re.sub(r'uww(\s|$)', lambda m: 'ūw' + m.group(1), result)
        # Supplement 2025: pausal tāʾ marbūṭa → -a (ġurfa, ḥanafīya); after ā it stays -h (ṣalāh)
        from arabic_transliterator.engine import strip_harakat
        if strip_harakat(unit_text).rstrip().endswith('\u0629'):
            result = re.sub(r'(?<=[^āīū\s\-])h(\s|$)', lambda m: m.group(1), result)
        return result


    # =========================================================================
    # OVERRIDE: format_partikel_al
    # Denkschrift §3: inseparable particle + article with a hyphen:
    # wa- + al- → wa-l-,  bi- + al- → bi-l-,  li- + al- → li-l- (not lil- as in ALA-LC)
    # Assimilation still applies: wa- + aš-šams → wa-š-šams
    # =========================================================================
    def format_partikel_al(self, partikel: str, cal: str,
                           is_syamsiyah: bool) -> str:
        """Particle + article with elision and assimilation to sun letters.
        Denkschrift §3: wa-, fa-, bi-, li-, ka-, la-, sa-, a- all take a hyphen; the article is elided after a
        vowel.

        Examples:
          wa + al-kitāb    → wa-l-kitāb
          bi + al-bayt     → bi-l-bayt
          li + al-ustāḏ    → li-l-ustāḏ   (not lil-)
          wa + aš-šams     → wa-š-šams
          bi + ar-raḥmān   → bi-r-raḥmān
        """
        art = self.get_cons(cal) if (is_syamsiyah and cal) else 'l'

        if partikel in self.INSEPARABLE_PARTICLES:
            if self._ends_vowel(partikel):
                # wa-l-kitāb, bi-l-bayt, wa-š-šams, bi-r-raḥmān (Supplement §7)
                return partikel + '-' + art + '-'
            return partikel + '-a' + art + '-'
        # Separable: after a vowel the article is elided across words (Supplement §2: "fī l-ġurfa"); after a
        # consonant it is written in full
        if self._ends_vowel(partikel):
            return partikel + ' ' + art + '-'
        return partikel + ' a' + art + '-'

    # =========================================================================
    # DMG names of the muqaṭṭa‘āt letters
    # =========================================================================
    def format_muqattha(self, char: str) -> str:
        DE = {
            ALIF: 'Alif',  'ب': 'Bāʾ',  'ت': 'Tāʾ',  'ث': 'Ṯāʾ',
            'ج':  'Ǧīm',   'ح': 'Ḥāʾ',  'خ': 'Ḫāʾ',  'د': 'Dāl',
            'ذ':  'Ḏāl',   'ر': 'Rāʾ',  'ز': 'Zayn',  'س': 'Sīn',
            'ش':  'Šīn',   'ص': 'Ṣād',  'ض': 'Ḍād',  'ط': 'Ṭāʾ',
            'ظ':  'Ẓāʾ',   'ع': AIN + 'Ayn', 'غ': 'Ġayn', 'ف': 'Fāʾ',
            'ق':  'Qāf',   'ك': 'Kāf',  'ل': 'Lām',  'م': 'Mīm',
            'ن':  'Nūn',   'و': 'Wāw',  'ه': 'Hāʾ',  'ء': 'Hamza',
            'ي':  'Yāʾ',
        }
        return DE.get(char, char)
