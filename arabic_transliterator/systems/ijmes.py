"""IJMES (International Journal of Middle East Studies). Profile: https://doi.org/10.5281/zenodo.25651794
"""

import re
from arabic_transliterator.arabic_constants import ALIF, YA, WAW
from arabic_transliterator.systems.base import BaseSystem

# IJMES: ʿ (U+02BF) for ‘ayn, ʾ (U+02BE) for hamzah
AIN    = '\u02bf'   # ʿ MODIFIER LETTER LEFT HALF RING
HAMZAH = '\u02be'   # ʾ MODIFIER LETTER RIGHT HALF RING


class EnglishIJMES(BaseSystem):

    system_id    = 'ijmes'
    display_name = 'IJMES'

    # -------------------------------------------------------------------------
    # CONSONANT TABLE — IJMES Transliteration Chart
    # -------------------------------------------------------------------------
    CONSONANTS = {
        'ب': 'b',    'ت': 't',    'ث': 'th',   'ج': 'j',
        'ح': 'ḥ',    'خ': 'kh',   'د': 'd',    'ذ': 'dh',
        'ر': 'r',    'ز': 'z',    'س': 's',    'ش': 'sh',
        'ص': 'ṣ',    'ض': 'ḍ',    'ط': 'ṭ',    'ظ': 'ẓ',
        'ع': AIN,    'غ': 'gh',   'ف': 'f',    'ق': 'q',
        'ك': 'k',    'ل': 'l',    'م': 'm',    'ن': 'n',
        'و': 'w',    'ه': 'h',    'ء': HAMZAH, 'ي': 'y',
        'ة': 'h',    # fallback; the base class handles tāʾ marbūṭa directly
    }

    TWO_CHAR = {'th', 'dh', 'sh', 'kh', 'gh'}

    # -------------------------------------------------------------------------
    # LONG VOWELS — macron, as in ALA-LC
    # -------------------------------------------------------------------------
    MAD = {
        ('a', ALIF): 'ā', ('a', '\u0649'): 'ā', ('a', '\u0622'): 'ā',
        ('i', YA):   'ī',
        ('u', WAW):  'ū',
    }

    LONG_VOWELS  = ('ā', 'ī', 'ū')
    DIFTONG_WAW  = 'aw'   # IJMES chart: au or aw (aw preferred)
    DIFTONG_YA   = 'ay'   # IJMES chart: ai or ay (ay preferred)

    ALIF_LAM_HYPHEN        = True   # al- with a hyphen
    LPMQ_WAQF_BRACKET      = False
    CAPITALIZE_FIRST       = True
    AMBIG_SEP              = False
    SYAMSIYAH_ASSIMILATION = False  # IJMES: no assimilation to sun letters
    ALIF_WASHAL_ELISION    = False  # Elision only after an inseparable particle, not between ordinary words
    PREFIX_SEP             = '-'    # guide: wa-, bi-, li- are joined with a hyphen
    # Guide: «al- is lowercase everywhere, except when the first word of a sentence» → Al-arḍ
    CAPITALIZE_ARTICLE     = True
    ARTICLE_HAMZA_HIDDEN   = True   # «Initial hamza is always dropped» (also after al-)
    TASYDID_DIGRAPH_HYPHEN = False  # al-Kashshāf (no hyphen rule)
    NO_DIGRAPH_SEP         = True   # Adham, akramathā (IJMES has no prime or separator)
    JALALAH_MERGE_WORD     = False  # no elision between words: ṣallā Allāh
    JALALAH_PREFIX_SEP     = '-'    # elision of particle + al: wa-llāh, bi-llāh, li-llāh
    BISMILLAH_MERGE        = True   # bismillāh (Merriam-Webster «bismillah»; not regulated by IJMES)
    PARTICLE_SPLIT = frozenset({'bi', 'li', 'fa'})   # guide: bi-, li-, wa- take a hyphen
    PREFIX_PRONOUN_SPLIT   = True   # bi-hi, la-hum — same wording as ALA-LC 16(b)
    IBN_SEPARATE           = True   # Guide: «Ali ibn Abi Talib», «Ibn Khaldun»
    TANWIN_WRITTEN         = False  # tanwīn is ignored (as in ALA-LC)
    TAJWID_CROSS           = False  # no tajwīd across words
    MAD_GUGUR              = False  # long vowels are not shortened
    MAD_SHILAH             = False  # no mad ṣilah: bi-hi, la-hu (also Qur'anic بِهِۦ)

    # =========================================================================
    # Tāʾ marbūṭa: the base class gives 'h' (pause) or 't' + vowel (construct). IJMES changes the pausal 'h' to
    # 'a': madrasah → madrasa
    # =========================================================================
    def post_process(self, result: str, unit_text: str,
                     is_final: bool, has_punct: bool) -> str:
        # Pausal tāʾ marbūṭa → 'a' (chart: "ة = a"; Word List: madrasa, "salat (ṣalāa in Arabic phrases)").
        # Only if the Arabic word ends in ة, NOT in an ordinary ه: فِقْه fiqh, وَجْه wajh.
        from arabic_transliterator.arabic_constants import TA_MARBU
        from arabic_transliterator.engine import strip_harakat
        unit_stripped = strip_harakat(unit_text).rstrip()
        ends_with_ta_marbuta = unit_stripped.endswith(TA_MARBU)

        if ends_with_ta_marbuta:
            # After a short vowel the 'h' is dropped (madrasah → madrasa). After a long ā it becomes 'a' (ṣalāh →
            # ṣalāa, Word List).
            result = re.sub(r'(?<=ā)h(\s|$)',
                            lambda m: 'a' + m.group(1), result)
            result = re.sub(r'(?<=[^āīū\s\-])h(\s|$)',
                            lambda m: m.group(1), result)

        # Chart, column Doubled: iyy "final form ī" → masculine nisba -ī (Word List: salafī/salafiyya, dhimmī,
        # bāzārī, wālī).
        # The feminine -iyya is unchanged: it does not end in 'iyy'.
        result = re.sub(r'iyy(\s|$)', lambda m: 'ī' + m.group(1), result)
        # Chart: uww "final form ū" ('aduww → 'adū)
        result = re.sub(r'uww(\s|$)', lambda m: 'ū' + m.group(1), result)
        # Word List: «Allah» — the divine name on its own takes a capital (ṣallā Allāh)
        result = re.sub(r'(?<![\wʾʿ-])all(?=āh)', 'All', result)
        return result

    # =========================================================================
    # An initial hamzah is always dropped (IJMES Guide), which the base class already does; a medial or final
    # hamzah stays ʾ.
    # =========================================================================

    # =========================================================================
    # The article: no assimilation = the SYAMSIYAH_ASSIMILATION switch; below: particle + article
    # =========================================================================
    def format_partikel_al(self, partikel: str, cal: str,
                           is_syamsiyah: bool) -> str:
        """IJMES elision (guide: "wa-l-, bi-l-, li-l-, la-l-"; chart note 3: "For the article, al- and -l-"):
        wa + al → wa-l-,  bi + al → bi-l-,  li + al → li-l- (not lil-).
        Separable particles (fī, min, 'an, ...) stay separate words: fī al-bayt.
        """
        if partikel in self.INSEPARABLE_PARTICLES:
            if self._ends_vowel(partikel):
                return partikel + '-l-'
            return partikel + '-al-'
        return partikel + ' al-'

    # =========================================================================
    # IJMES names of the muqaṭṭa‘āt letters
    # =========================================================================
    def format_muqattha(self, char: str) -> str:
        EN = {
            ALIF: 'Alif',  'ب': 'Bā',   'ت': 'Tā',   'ث': 'Thā',
            'ج':  'Jīm',   'ح': 'Ḥā',   'خ': 'Khā',  'د': 'Dāl',
            'ذ':  'Dhāl',  'ر': 'Rā',   'ز': 'Zāy',  'س': 'Sīn',
            'ش':  'Shīn',  'ص': 'Ṣād',  'ض': 'Ḍād',  'ط': 'Ṭā',
            'ظ':  'Ẓā',    'ع': '\u02bfAyn', 'غ': 'Ghayn', 'ف': 'Fā',
            'ق':  'Qāf',   'ك': 'Kāf',  'ل': 'Lām',  'م': 'Mīm',
            'ن':  'Nūn',   'و': 'Wāw',  'ه': 'Hā',   'ء': 'Hamzah',
            'ي':  'Yā',
        }
        return EN.get(char, char)
