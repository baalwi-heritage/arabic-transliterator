"""BaAlwi Indonesia. Profile: https://doi.org/10.5281/zenodo.25664595
"""

from arabic_transliterator.arabic_constants import ALIF, YA, WAW
from arabic_transliterator.systems.base import BaseSystem

AIN    = '\u2018'   # ' LEFT SINGLE QUOTATION MARK
HAMZAH = '\u2019'   # ' RIGHT SINGLE QUOTATION MARK


class IndonesianBaAlwi(BaseSystem):

    system_id    = 'baalwi'
    display_name = 'BaAlwi App (ID)'

    CONSONANTS = {
        'ب': 'b',  'ت': 't',  'ث': 'ts', 'ج': 'j',
        'ح': 'ḥ',  'خ': 'kh', 'د': 'd',  'ذ': 'dz',
        'ر': 'r',  'ز': 'z',  'س': 's',  'ش': 'sy',
        'ص': 'sh', 'ض': 'dh', 'ط': 'th', 'ظ': 'zh',
        'ع': AIN,  'غ': 'gh', 'ف': 'f',  'ق': 'q',
        'ك': 'k',  'ل': 'l',  'م': 'm',  'ن': 'n',
        'و': 'w',  'ه': 'h',  'ء': HAMZAH, 'ي': 'y',
        'ة': 'h',
    }

    TWO_CHAR = {'ts','kh','dz','sy','sh','dh','th','zh','gh'}

    MAD = {
        ('a', ALIF): 'ā', ('a', '\u0649'): 'ā', ('a', '\u0622'): 'ā',
        ('i', YA):   'ī',
        ('u', WAW):  'ū',
    }

    LONG_VOWELS  = ('ā', 'ī', 'ū')
    DIFTONG_WAW  = 'aw'
    DIFTONG_YA   = 'ay'
    ALIF_LAM_HYPHEN   = False
    LPMQ_WAQF_BRACKET = False
    AMBIG_SEP         = True
    IQLAB_IN_WORD     = True    # dzambin, ambiyā’
    TANWIN_WASHAL_NUN = True    # muḥammadinin nabiyy
    HYPHEN_MISREAD_ONLY = True  # hyphens only prevent misreading
    CAPITALIZE_NAMES  = True    # data/proper_names.json
    VOCATIVE_YA_SPLIT = True    # vocative yā in Uthmani spelling is separated: yā ayyuhā, yā qawm
    HYPHEN_DIGRAPH_SAME_NEXT = True  # unvowelled sy + y: khasy-yatillāh, masy-yā
    PARTICLE_MAD_GUGUR = True   # the long vowel of a particle is shortened before hamzat al-waṣl: ‘alan nabiyy, ‘alal ‘arsy
    IDGHAM_MUTAJANISAIN = True  # follows tajwīd: ‘abattum, qat tabayyan
    PARTICLE_FUSED = frozenset({'ما', 'من'})   # limā, liman, bimā stay joined
    PARTICLE_SPLIT = frozenset({'bi', 'li', 'fa'})   # bi raḥmatika, li dzunūbī, fa tarḥamuhā
    YA_JALALAH_SPLIT = True     # yā Allāhu
    IMALAH_VOWEL = 'ē'      # majrēhā (QS 11:41, imālah marked with ۪)
    SIN_SAD_MARK = True     # yabsuthu, basthah (ص marked with a small س, Ḥafṣ)

    def format_muqattha(self, char: str) -> str:
        # the diphthong of this system is «ay»: ‘Ayn, Ghayn
        return {'ع': AIN + 'Ayn', 'غ': 'Ghayn'}.get(char) or super().format_muqattha(char)
