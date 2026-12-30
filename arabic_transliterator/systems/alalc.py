"""ALA-LC Arabic Romanization Table (2012). "Rule" refers to the rule numbers of that table.

Profile: https://doi.org/10.5281/zenodo.25651220
"""

from arabic_transliterator.arabic_constants import ALIF, YA, WAW
from arabic_transliterator.systems.base import BaseSystem

# ALA-LC: ʻ (U+02BB) for ‘ayn, ʼ (U+02BC) for hamzah
AIN    = '\u02bb'   # ʻ MODIFIER LETTER TURNED COMMA
HAMZAH = '\u02bc'   # ʼ MODIFIER LETTER APOSTROPHE


class EnglishALALC(BaseSystem):

    system_id    = 'alalc'
    display_name = 'ALA-LC'

    # -------------------------------------------------------------------------
    # CONSONANT TABLE — ALA-LC 2012, page 1
    # -------------------------------------------------------------------------
    CONSONANTS = {
        'ب': 'b',    'ت': 't',    'ث': 'th',   'ج': 'j',
        'ح': 'ḥ',    'خ': 'kh',   'د': 'd',    'ذ': 'dh',
        'ر': 'r',    'ز': 'z',    'س': 's',    'ش': 'sh',
        'ص': 'ṣ',    'ض': 'ḍ',    'ط': 'ṭ',    'ظ': 'ẓ',
        'ع': AIN,    'غ': 'gh',   'ف': 'f',    'ق': 'q',
        'ك': 'k',    'ل': 'l',    'م': 'm',    'ن': 'n',
        'و': 'w',    'ه': 'h',    'ء': HAMZAH, 'ي': 'y',
        'ة': 'h',
    }

    TWO_CHAR = {'th', 'dh', 'sh', 'kh', 'gh'}

    # -------------------------------------------------------------------------
    # LONG VOWELS — macron, as in ALA-LC
    # -------------------------------------------------------------------------
    LONG_VOWELS  = ('ā', 'ī', 'ū')
    DIFTONG_WAW  = 'aw'   # Rule 1(c)
    DIFTONG_YA   = 'ay'   # Rule 1(c)

    ALIF_LAM_HYPHEN        = True   # Rule 17(a): al- with a hyphen
    LPMQ_WAQF_BRACKET      = False
    CAPITALIZE_FIRST       = True
    AMBIG_SEP              = False  # ALA-LC does not separate digraphs with a hyphen
    SYAMSIYAH_ASSIMILATION = False  # Rule 17(c): no assimilation to sun letters
    ALIF_WASHAL_ELISION    = False  # al- is always written in full, without elision
    PREFIX_SEP             = '-'    # Rule 16(b): bi-hi, wa-ma'ahu; Rule 9: bi-ihtimām
    IBN_SEPARATE           = True   # bibliographic form: «ʻAlī ibn Abī Bakr»
    CAPITALIZE_ARTICLE     = False  # Rule 18(a): "al is given in lower case in all positions"
    MAD = {
        ('a', ALIF): 'ā', ('a', '\u0649'): 'á', ('a', '\u0622'): 'ā',   # Rule 6(a): ى → á
        ('i', YA):   'ī',
        ('u', WAW):  'ū',
    }
    ARTICLE_HAMZA_HIDDEN   = True   # Rule 8(a): al-aṣl, al-āthār (hamzah after the article)
    TASYDID_DIGRAPH_HYPHEN = False  # Rule 11(c): al-Kashshāf
    DIGRAPH_PRIME          = '\u02b9'   # Rule 21(a): Adʹham, akramatʹhā
    PREFIX_PRONOUN_SPLIT   = True   # Rule 16(b), 13: bi-hi, la-hum
    JALALAH_MERGE_WORD     = False  # Rule 13/23: ṣallá Allāh; billāh, lillāh, bismillāh
    BISMILLAH_MERGE        = True   # Rule 23: bismillāh
    TANWIN_WRITTEN         = False  # Rule 12: tanwīn is ignored
    TAJWID_CROSS           = False  # no idghām/iqlāb/ikhfā’
    MAD_GUGUR              = False  # long vowels are not shortened
    PARTICLE_SPLIT = frozenset({'bi', 'li', 'fa'})   # Rule 16(b): bi-raḥmatika, fa-zādahumu
    MAD_SHILAH             = False  # no mad ṣilah: bi-hi, la-hu (also Qur'anic بِهِۦ)

    def pre_decode(self, text: str) -> str:
        import re
        # Rule 6(a): Uthmani ىٰ = alif maqṣūrah → á;  Rule 12(a): tanwīn on ى is written (maʻnan)
        text = self.canonical_marks(text)      # NFC mark order (tanwīn before shaddah)
        text = text.replace('\u0649\u0670', '\u0649')
        # (tanwīn fatḥ U+064B, also the Qur'anic forms U+0657 / U+08F0)
        text = re.sub('[\u064B\u0657\u08F0]\u0649|\u0649[\u064B\u0657\u08F0]', '\u064E\u0646\u0652', text)
        return text

    # =========================================================================
    # OVERRIDE: ALA-LC post-processing
    # Rule 11(b)(2): final iyy → ī (المصريّ → al-Miṣrī)
    # Rule 11(b)(1): medial iyy → īy (المصريّة → al-Miṣrīyah)
    # =========================================================================
    def post_process(self, result: str, unit_text: str,
                     is_final: bool, has_punct: bool) -> str:
        import re
        # The engine writes full i‘rāb within a sentence in every system, so a nisbah inside a sentence keeps its
        # ending (al-Jāwiyyu, as in IJMES and DMG).
        # Rule 6(c)/11(b)(2): truly final only when the word ends the sentence or unit. There the base class has
        # already dropped the case vowel, so 'iyy' is directly followed by the end of the word.
        result = re.sub(r'iyy(\s|$)', lambda m: 'ī' + m.group(1), result)
        result = re.sub(r'iyy(?=[aiu]\w)', 'īy', result)
        # Rule 11(a)(1): ūw — medial and final (qūwah, 'adūw)
        result = re.sub(r'uww', 'ūw', result)
        # The divine name on its own is a proper name → capital (ṣallá Allāh, wa-Allāh)
        if not self.JALALAH_MERGE_WORD:
            result = re.sub(r'(?<![\w\u02bb\u02bc])all(?=āh)', 'All', result)
        return result

    # =========================================================================
    # The article: no assimilation (Rule 17c) = the SYAMSIYAH_ASSIMILATION switch; below: particle + article
    # "The lam of the article is always romanized l, whether it is followed by a sun letter or not."
    # =========================================================================
    def format_partikel_al(self, partikel: str, cal: str, is_syamsiyah: bool) -> str:
        """Rule 17(b): after an inseparable prefix the article is ALWAYS written 'al' in full: "bi-al-tamām
        wa-al-kamāl". The only contraction is li + al → lil- (note to Rule 17(b): lil-Shirbīnī).
        Separable particles (fī, min, 'an, ...) stay separate words: "Urjūzah fī al-ṭibb" (example in Rule
        7(a)).
        """
        if partikel == 'li':
            return 'lil-'
        if partikel in self.INSEPARABLE_PARTICLES:
            return partikel + '-al-'
        return partikel + ' al-'

    # =========================================================================
    # ALA-LC names of the muqaṭṭa‘āt letters
    # =========================================================================
    def format_muqattha(self, char: str) -> str:
        EN = {
            ALIF: 'Alif',  'ب': 'Bā',   'ت': 'Tā',   'ث': 'Thā',
            'ج':  'Jīm',   'ح': 'Ḥā',   'خ': 'Khā',  'د': 'Dāl',
            'ذ':  'Dhāl',  'ر': 'Rā',   'ز': 'Zāy',  'س': 'Sīn',
            'ش':  'Shīn',  'ص': 'Ṣād',  'ض': 'Ḍād',  'ط': 'Ṭā',
            'ظ':  'Ẓā',    'ع': '\u02bbAyn', 'غ': 'Ghayn', 'ف': 'Fā',
            'ق':  'Qāf',   'ك': 'Kāf',  'ل': 'Lām',  'م': 'Mīm',
            'ن':  'Nūn',   'و': 'Wāw',  'ه': 'Hā',   'ء': 'Hamzah',
            'ي':  'Yā',
        }
        return EN.get(char, char)
