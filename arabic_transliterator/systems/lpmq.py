"""Kemenag RI-LPMQ (1987 joint ministerial decree; Pedoman Tajwid Transliterasi, 2007).

Profile: https://doi.org/10.5281/zenodo.25647796
"""

from arabic_transliterator.arabic_constants import ALIF, YA, WAW
from arabic_transliterator.systems.base import BaseSystem

AIN    = '\u2018'
HAMZAH = '\u2019'


class IndonesianLPMQ(BaseSystem):

    system_id    = 'lpmq'
    display_name = 'Kemenag RI'

    CONSONANTS = {
        'ب': 'b',  'ت': 't',  'ث': 'ṡ',  'ج': 'j',
        'ح': 'ḥ',  'خ': 'kh', 'د': 'd',  'ذ': 'ż',
        'ر': 'r',  'ز': 'z',  'س': 's',  'ش': 'sy',
        'ص': 'ṣ',  'ض': 'ḍ',  'ط': 'ṭ',  'ظ': 'ẓ',
        'ع': AIN,  'غ': 'g',  'ف': 'f',  'ق': 'q',
        'ك': 'k',  'ل': 'l',  'م': 'm',  'ن': 'n',
        'و': 'w',  'ه': 'h',  'ء': HAMZAH, 'ي': 'y',
        'ة': 'h',
    }

    TWO_CHAR = {'kh', 'sy'}

    MAD = {
        ('a', ALIF): 'ā', ('a', '\u0649'): 'ā', ('a', '\u0622'): 'ā',
        ('i', YA):   'ī',
        ('u', WAW):  'ū',
    }

    LONG_VOWELS  = ('ā', 'ī', 'ū')
    DIFTONG_WAW  = 'au'
    DIFTONG_YA   = 'ai'
    ALIF_LAM_HYPHEN   = True
    LPMQ_WAQF_BRACKET = True     # final vowel dropped in pause is written in brackets: raḥīm(i) (base._waqf_bracket_unit)
    PARTICLE_MAD_GUGUR     = True    # ‘alan-nabiyy, ‘alallāh
    ALLADZI_HYPHEN         = True    # ṣirāṭal-lażīna
    HYPHEN_MISREAD_ONLY    = True    # hyphens only prevent misreading: dun-yā, yudrik-hu, nas-yam
    TASYDID_DIGRAPH_HYPHEN = False   # yasysyaqqaqu, musakhkhar (not yasy-syaqqaqu)
    VOCATIVE_YA_SPLIT      = True    # yā ayyuhal-lażīna
    WAQF_MUANAQAH          = True    # lā raiba fīh(i), hudal
    IDGHAM_MUTAJANISAIN    = True    # qat tabayyana, qur rabbi (2007 guideline §B.5–6)
    TANWIN_WASHAL_NUN      = True    # lūṭinil-mursalūn, maṡalanil-qaumu
    HYPHEN_DIGRAPH_SAME_NEXT = True  # khasy-yatillāh
    PARTICLE_HAMZA_JOIN    = True    # bi’iżnihī, bi’asmā’i (joined, as in the Kemenag text)
    ARTICLE_HAMZA_HIDDEN   = True    # al-arḍ at the start of a sentence (not al-’arḍ)
    IQLAB_IN_WORD          = True    # ambi’hum, ambiyā’
    SAKTAH_SEP             = '…'     # man…rāq, marqadinā…hāżā (quran.kemenag.go.id)
    IMALAH_VOWEL           = 'ê'     # majrêhā (Kemenag Latin text)
    SIN_SAD_MARK           = True    # yabsuṭ, basṭah (Kemenag Latin text)
    WAQF_SALI_LANJUT       = False   # the Kemenag Latin text pauses at ۖ: khairā(n), al-waṣiyyatu

    def format_muqattha(self, char: str) -> str:
        """Names of the muqaṭṭa‘āt letters with LPMQ diacritics (ṣ, ṭ, ṡ, ż, ḍ, ẓ)."""
        LQ = {
            ALIF: 'Alif', 'ب': 'Bā',  'ت': 'Tā',  'ث': 'Ṡā',
            'ج':  'Jīm',  'ح': 'Ḥā',  'خ': 'Khā', 'د': 'Dāl',
            'ذ':  'Żāl',  'ر': 'Rā',  'ز': 'Zāy', 'س': 'Sīn',
            'ش':  'Syīn', 'ص': 'Ṣād', 'ض': 'Ḍād', 'ط': 'Ṭā',
            'ظ':  'Ẓā',   'ع': '\u2018Ain', 'غ': 'Gain', 'ف': 'Fā',
            'ق':  'Qāf',  'ك': 'Kāf', 'ل': 'Lām', 'م': 'Mīm',
            'ن':  'Nūn',  'و': 'Wāw', 'ه': 'Hā',  'ء': 'Hamzah',
            'ي':  'Yā',
        }
        return LQ.get(char, char)
