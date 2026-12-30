"""Nahdliyyin, following the Latin text of the NU Online Qur'an.

Profile: https://doi.org/10.5281/zenodo.25649047
"""

import re

from arabic_transliterator.arabic_constants import ALIF, YA, WAW, ALIF_MAQSU, ALIF_MAD
from arabic_transliterator.systems.base import BaseSystem

AIN    = '\u2018'   # ' LEFT SINGLE QUOTATION MARK (for ع)
HAMZAH = "'"        # plain apostrophe U+0027 (for ء)
H_BREVE = '\u1e2b'  # ḫ — h with breve below, only for ح

# Letters that turn a preceding nūn into ng (ikhfā’)
IKHFA_NG = frozenset('قك')   # qāf and kāf


class IndonesianNahdliyyin(BaseSystem):

    system_id    = 'nahdliyyin'
    display_name = 'Nahdliyyin'

    CONSONANTS = {
        'ب': 'b',     'ت': 't',     'ث': 'ts',    'ج': 'j',
        'ح': H_BREVE, 'خ': 'kh',    'د': 'd',     'ذ': 'dz',
        'ر': 'r',     'ز': 'z',     'س': 's',     'ش': 'sy',
        'ص': 'sh',    'ض': 'dl',    'ط': 'th',    'ظ': 'dh',
        'ع': AIN,     'غ': 'gh',    'ف': 'f',     'ق': 'q',
        'ك': 'k',     'ل': 'l',     'م': 'm',     'ن': 'n',
        'و': 'w',     'ه': 'h',     'ء': HAMZAH,  'ي': 'y',
        'ة': 'h',
    }

    TWO_CHAR = {'ts','kh','dz','sy','sh','dl','th','dh','gh'}

    # Long vowels with circumflex (â î û)
    MAD = {
        ('a', ALIF):     'â',
        ('a', ALIF_MAQSU): 'â',
        ('a', ALIF_MAD): 'â',
        ('i', YA):       'î',
        ('u', WAW):      'û',
    }

    LONG_VOWELS  = ('â', 'î', 'û')
    DIFTONG_WAW  = 'au'
    DIFTONG_YA   = 'ai'
    ALIF_LAM_HYPHEN   = True
    LPMQ_WAQF_BRACKET = False
    PARTICLE_MAD_GUGUR   = True   # ‘alal-kâfirîn, fillâhi
    VOCATIVE_YA_SPLIT    = True   # yâ ayyuhan-nâs
    IDGHAM_MUTAJANISAIN  = True   # qat tabayyana, arattum, qur rabbi
    TANWIN_WASHAL_NUN    = True   # lûthinil-mursalûn
    HYPHEN_BEFORE_H      = True   # min-hâ, tundzir-hum, an-hâr
    HYPHEN_NY            = True   # dun-yâ, khasy-yah
    MAUSHUL_NO_HYPHEN    = True   # walladzîna (but wal-laili)
    ALLADZI_HYPHEN       = True   # wakhtilâfil-laili, minal-laili (except the relative pronoun: minalladzîna)
    PARTICLE_HAMZA_JOIN  = True   # bi'âyâtî, li'âdama
    ISTIFHAM_HAMZA_SPLIT = True   # a andzartahum, a idzâ; a fa lâ, a wa lam
    ARTICLE_HAMZA_HIDDEN = True   # al-ardl (not al-'ardl)
    IQLAB_IN_WORD        = True   # ambi'hum, ambiyâ'
    TASYDID_DIGRAPH_HYPHEN = False  # kadzdzabû, musakhkhar
    IMALAH_VOWEL         = 'ê'    # majrêhâ (circumflex, like â)
    # SIN_SAD_MARK stays False: NU Online writes ص (yabshuthu, bashthah)
    PARTICLE_SPLIT = frozenset({'fa'})   # fa zâdahum; bi/li stay joined

    # -------------------------------------------------------------------------
    # Override: ikhfā’ ng before qāf and kāf
    # -------------------------------------------------------------------------
    def handle_ikhfa(self, next_char: str) -> str | None:
        """Unvowelled nūn before qāf/kāf → ng."""
        if next_char in IKHFA_NG:
            return 'ng'
        return None

    # -------------------------------------------------------------------------
    # Override: Nahdliyyin names of the muqaṭṭa‘āt letters
    # -------------------------------------------------------------------------
    def post_process(self, result: str, unit_text: str,
                     is_final: bool, has_punct: bool) -> str:
        """Mad layyin in pause: a diphthong in the last syllable takes a circumflex — khaîr, khaûf, quraîsy (as at
        the verse endings of NU Online).
        """
        if not (is_final or has_punct):
            return result
        core = result.rstrip()
        m = re.search(r'a([iu])([^\saiuâîû]{1,3})$', core)
        if m:
            core = core[:m.start(1)] + {'i': 'î', 'u': 'û'}[m.group(1)] + m.group(2)
        return core + result[len(result.rstrip()):]

    def format_muqattha(self, char: str) -> str:
        NU = {
            ALIF: 'Alif', 'ب': 'Bâ',  'ت': 'Tâ',   'ث': 'Tsâ',
            'ج': 'Jîm',  'ح': H_BREVE+'â', 'خ': 'Khâ', 'د': 'Dâl',
            'ذ': 'Dzâl', 'ر': 'Râ',   'ز': 'Zâi',  'س': 'Sîn',
            'ش': 'Syîn', 'ص': 'Shâd', 'ض': 'Dlâd', 'ط': 'Thâ',
            'ظ': 'Dhâ',  'ع': AIN + 'Aîn', 'غ': 'Ghain', 'ف': 'Fâ',
            'ق': 'Qâf',  'ك': 'Kâf',  'ل': 'Lâm',  'م': 'Mîm',
            'ن': 'Nûn',  'و': 'Wâw',  'ه': 'Hâ',   'ي': 'Yâ',
        }
        return NU.get(char, char)
