"""BaAlwi English: the reading rules of BaAlwi Indonesia with a letter table for English readers.

Profile: https://doi.org/10.5281/zenodo.25664592
"""

from arabic_transliterator.arabic_constants import ALIF
from arabic_transliterator.systems.baalwi import IndonesianBaAlwi

AIN    = '‘'
HAMZAH = '’'


class EnglishBaAlwi(IndonesianBaAlwi):

    system_id    = 'english'
    display_name = 'BaAlwi App (EN)'

    CONSONANTS = {
        'ب': 'b',  'ت': 't',  'ث': 'th', 'ج': 'j',
        'ح': 'ḥ',  'خ': 'kh', 'د': 'd',  'ذ': 'dh',
        'ر': 'r',  'ز': 'z',  'س': 's',  'ش': 'sh',
        'ص': 'ṣ',  'ض': 'ḍ',  'ط': 'ṭ',  'ظ': 'ẓ',
        'ع': AIN,  'غ': 'gh', 'ف': 'f',  'ق': 'q',
        'ك': 'k',  'ل': 'l',  'م': 'm',  'ن': 'n',
        'و': 'w',  'ه': 'h',  'ء': HAMZAH, 'ي': 'y',
        'ة': 'h',
    }

    TWO_CHAR = {'th', 'dh', 'sh', 'kh', 'gh'}

    def format_muqattha(self, char: str) -> str:
        """English names of the muqaṭṭa‘āt letters, with academic diacritics (ṣ, ṭ, ḍ, ẓ, th, dh, sh)."""
        EN = {
            ALIF: 'Alif', 'ب': 'Bā',  'ت': 'Tā',  'ث': 'Thā',
            'ج':  'Jīm',  'ح': 'Ḥā',  'خ': 'Khā', 'د': 'Dāl',
            'ذ':  'Dhāl', 'ر': 'Rā',  'ز': 'Zāy', 'س': 'Sīn',
            'ش':  'Shīn', 'ص': 'Ṣād', 'ض': 'Ḍād', 'ط': 'Ṭā',
            'ظ':  'Ẓā',   'ع': '‘Ayn', 'غ': 'Ghayn', 'ف': 'Fā',
            'ق':  'Qāf',  'ك': 'Kāf', 'ل': 'Lām', 'م': 'Mīm',
            'ن':  'Nūn',  'و': 'Wāw', 'ه': 'Hā',  'ء': 'Hamzah',
            'ي':  'Yā',
        }
        return EN.get(char, char)
