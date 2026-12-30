"""Arabic Unicode constants and closed lists of words with special spelling.
"""

FATHAH          = '\u064e'
KASRAH          = '\u0650'
DHAMMAH         = '\u064f'
TANWIN_FAT      = '\u064b'
TANWIN_KAS      = '\u064d'
TANWIN_DHA      = '\u064c'
TANWIN_FAT_SEQ  = '\u0657'
TANWIN_KAS_SEQ  = '\u0656'
TANWIN_DHA_SEQ  = '\u065e'
SUKUN           = '\u0652'
SUKUN_UTH       = '\u06e1'
TASYDID         = '\u0651'

# Basic letters
ALIF            = '\u0627'
ALIF_MAD        = '\u0622'
ALIF_MAQSU      = '\u0649'
ALIF_WASHAL     = '\u0671'
WAW             = '\u0648'
YA              = '\u064a'
LAM             = '\u0644'
KAF             = 'ك'
NUN             = '\u0646'
BA              = '\u0628'
TA_MARBU        = '\u0629'
TATWEEL         = '\u0640'

# Hamzah carriers
ALIF_HAMZA_ABOVE = '\u0623'
ALIF_HAMZA_BELOW = '\u0625'
YA_HAMZA         = '\u0626'
WAW_HAMZA        = '\u0624'
HAMZA_ABOVE      = '\u0654'
HAMZA_BELOW      = '\u0655'
HAMZA            = '\u0621'   # ء

# Special Uthmani characters
SUPERSCRIPT_ALIF      = '\u0670'
SMALL_WAW             = '\u06e5'
SMALL_YEH             = '\u06e6'
SMALL_HIGH_YEH        = '\u06e7'
SMALL_HIGH_MEEM       = '\u06e2'
SMALL_LOW_MEEM        = '\u06ed'   # ۭ iqlāb below tanwīn kasrah: ءَايَٰتِۭ بَيِّنَٰتٖ
SMALL_HIGH_SEEN       = '\u06dc'
RECTANGULAR_ZERO      = '\u06e0'
ROUND_ZERO            = '\u06df'
MADDAH_ABOVE          = '\u0653'
IMALAH_MARK           = '\u06ea'   # ۪ imālah (QS 11:41 مَجۡر۪ىٰهَا majrēhā)
SMALL_HIGH_THREE_DOTS = '\u06db'

# Set of marks (for is_harakat)
ALL_HARAKAT = {
    FATHAH, KASRAH, DHAMMAH,
    TANWIN_FAT, TANWIN_KAS, TANWIN_DHA,
    TANWIN_FAT_SEQ, TANWIN_KAS_SEQ, TANWIN_DHA_SEQ,
    SUKUN, SUKUN_UTH, TASYDID,
    SUPERSCRIPT_ALIF, SMALL_WAW, SMALL_YEH, SMALL_HIGH_YEH,
    SMALL_HIGH_MEEM, SMALL_LOW_MEEM, SMALL_HIGH_SEEN, RECTANGULAR_ZERO,
    ROUND_ZERO, MADDAH_ABOVE, HAMZA_ABOVE, HAMZA_BELOW,
    SMALL_HIGH_THREE_DOTS, IMALAH_MARK,
}

import unicodedata as _ud
ALL_MARKS = frozenset(ALL_HARAKAT) | frozenset(
    chr(_c) for _r in ((0x0610, 0x061A), (0x064B, 0x065F), (0x0670, 0x0670), (0x06D6, 0x06ED),
                       (0x08D3, 0x08FF))
    for _c in range(_r[0], _r[1] + 1) if _ud.category(chr(_c)) == 'Mn')

# Attached pronouns (skeleton without ḥarakāt): بِهِ, لَهُمْ, فِيكُمْ, بِنَا — one list for every particle check
# (splitting fī, joining bi/li, PREFIX_PRONOUN_SPLIT)
DHAMIR_SUFFIX = frozenset({'ه', 'ها', 'هم', 'هما', 'هن', 'ك', 'كم', 'كما', 'كن', 'نا'})

# Words beginning with أَفَ / أَوَ that are NOT interrogative hamzah + fa/wa (ISTIFHAM_HAMZA_SPLIT), beyond those
# already recognised by shape (the rest begins with ا/ى/ي or is short): أَفَضْتُمْ afadltum, أَفَلَتْ afalat
ISTIFHAM_FA_WA_AKAR = frozenset({'افضتم', 'افلت'})

# Sun letters (for assimilation of the article)
SYAMSIYAH = frozenset('ت ث د ذ ر ز س ش ص ض ط ظ ل ن'.split())

# Unicode ligature → expanded Arabic text
ARABIC_LIGATURES = {
    # Only OFFICIAL Unicode code points (official names in the comments), no private-use characters. They are
    # replaced by fully vocalised text before transliteration.
    # — Arabic Presentation Forms-A (U+FDF0–FDFF) —
    '\uFDF0': '\u060c',                         # SALLA USED AS KORANIC STOP SIGN → pause sign
    '\uFDF1': '\u060c',                         # QALA USED AS KORANIC STOP SIGN → pause sign
    '\uFDF2': 'اللَّهُ',                # ALLAH
    '\uFDF3': 'أَكْبَر',                 # AKBAR
    '\uFDF4': 'مُحَمَّد',                # MOHAMMAD
    '\uFDF5': 'صَلَّى اللَّهُ عَلَيْهِ وَ سَلَّمَ',   # SALAM (صلعم, abbreviation of the ṣalawāt)
    '\uFDF6': 'رَسُول',                  # RASOUL
    '\uFDF7': 'عَلَيْهِ',                # ALAYHE
    '\uFDF8': 'وَ سَلَّمَ',              # WASALLAM
    '\uFDF9': 'صَلَّى',                  # SALLA
    '\uFDFA': 'صَلَّى اللَّهُ عَلَيْهِ وَ سَلَّمَ',   # SALLALLAHOU ALAYHE WASALLAM
    '\uFDFB': 'جَلَّ جَلَالُهُ',            # JALLAJALALOUHOU
    '\uFDFD': 'بِسْمِ اللَّهِ الرَّحْمَانِ الرَّحِيمِ',   # BISMILLAH AR-RAHMAN AR-RAHEEM
    '\uFDFE': 'سُبْحَانَهُ وَتَعَالَى',       # SUBHAANAHU WA TAAALAA
    '\uFDFF': 'عَزَّ وَجَلَّ',              # AZZA WA JALL
    '\uFDCF': 'سَلَامُهُ عَلَيْنَا',           # SALAAMUHU ALAYNAA (Unicode 14)
    '\uFDCC': 'صَلَّى اللَّهُ عَلَيْهِ وَعَلَى آلِهِ وَ سَلَّمَ',  # SALLALLAHU ALAYHI WA-ALAA AALIHEE WA-SALLAM (Unicode 17)
    # — Unicode 14 honorifics (U+FD40–FD4F) —
    '\uFD40': 'رَحِمَهُ اللَّهُ',            # RAHIMAHU ALLAAH
    '\uFD41': 'رَضِيَ اللَّهُ عَنْهُ',        # RADI ALLAAHU ANH
    '\uFD42': 'رَضِيَ اللَّهُ عَنْهَا',       # RADI ALLAAHU ANHAA
    '\uFD43': 'رَضِيَ اللَّهُ عَنْهُمْ',      # RADI ALLAAHU ANHUM
    '\uFD44': 'رَضِيَ اللَّهُ عَنْهُمَا',     # RADI ALLAAHU ANHUMAA
    '\uFD45': 'رَضِيَ اللَّهُ عَنْهُنَّ',     # RADI ALLAAHU ANHUNNA
    '\uFD46': 'صَلَّى اللَّهُ عَلَيْهِ وَآلِهِ',     # SALLALLAAHU ALAYHI WA-AALIH
    '\uFD47': 'عَلَيْهِ السَّلَامُ',          # ALAYHI AS-SALAAM
    '\uFD48': 'عَلَيْهِمُ السَّلَامُ',        # ALAYHIM AS-SALAAM
    '\uFD49': 'عَلَيْهِمَا السَّلَامُ',       # ALAYHIMAA AS-SALAAM
    '\uFD4A': 'عَلَيْهِ الصَّلَاةُ وَالسَّلَامُ',   # ALAYHI AS-SALAATU WAS-SALAAM
    '\uFD4B': 'قُدِّسَ سِرُّهُ',            # QUDDISA SIRRAH
    '\uFD4C': 'صَلَّى اللَّهُ عَلَيْهِ وَآلِهِ وَ سَلَّمَ',  # SALLALLAHU ALAYHI WAAALIHEE WA-SALLAM
    '\uFD4D': 'عَلَيْهَا السَّلَامُ',         # ALAYHAA AS-SALAAM
    '\uFD4E': 'تَبَارَكَ وَتَعَالَى',         # TABAARAKA WA-TAAALAA
    '\uFD4F': 'رَحِمَهُمُ اللَّهُ',          # RAHIMAHUM ALLAAH
}

# Muqaṭṭa‘āt (openings of sūrahs), 14 forms. Key = letter skeleton without any mark; recognised only when the word
# has no vowel marks (see _process_segments). Value = the letters in reading order.
MUQATTAT = {                       # key = letter skeleton (without marks)
    'طه':    ('ط', 'ه'),                # 20:1
    'يس':    ('ي', 'س'),                # 36:1
    'ص':     ('ص',),                    # 38:1
    'حم':    ('ح', 'م'),                # 40-46:1
    'ق':     ('ق',),                    # 50:1
    'ن':     ('ن',),                    # 68:1
    'طس':    ('ط', 'س'),                # 27:1
    'الم':   ('ا', 'ل', 'م'),           # 2,3,29-32:1
    'الر':   ('ا', 'ل', 'ر'),           # 10-12,14-15:1
    'طسم':   ('ط', 'س', 'م'),           # 26,28:1
    'عسق':   ('ع', 'س', 'ق'),           # 42:2
    'المص':  ('ا', 'ل', 'م', 'ص'),      # 7:1
    'المر':  ('ا', 'ل', 'م', 'ر'),      # 13:1
    'كهيعص': ('ك', 'ه', 'ي', 'ع', 'ص'), # 19:1
}

# Qur'anic pause sign → Latin punctuation
WAQAF_SIGNS = {
    '\u06D6': ',',
    '\u06D7': '.',
    '\u06D8': '.',
    '\u06DA': ',',
    '\u06D9': '',   # ignored
}

# Arabic-Indic and Persian digits → Latin digits (str.translate)
ARABIC_DIGITS = {**{0x0660 + k: str(k) for k in range(10)}, **{0x06F0 + k: str(k) for k in range(10)}}

# Standard words whose LONG ALIF IS NOT WRITTEN in ordinary spelling (the Qur'an writes a dagger alif ٰ). A closed
# list, not a guess: the same word is always read the same way. Key = letter skeleton (no ḥarakāt, alif
# normalised); value = indexes of the letters whose fatḥah is read long. Prefixed particles (و ف ب ل ك) and
# pronoun suffixes are handled by base._implicit_alif.
IMPLICIT_ALIF = {
    'هذا': 0, 'هذه': 0, 'هذان': 0, 'هذين': 0, 'هؤلاء': 0,   # hā-dzā …
    'ذلك': 0, 'ذلكم': 0, 'ذلكما': 0, 'ذلكن': 0,                  # dzālika …
    'لكن': 0,                                                   # lākin(na)
    'اله': 1,                                                   # ilāh (إِلَه)
    'اولئك': 2,                                                 # ulā’ika (أُولَئِكَ)
    'اولئكم': 2,                                                # ulā’ikum
    'رحمن': 2,                                                  # raḥmān
    'سموات': 1,                                                 # samāwāt
}
IMPLICIT_ALIF_SUFFIX = ('', 'ه', 'ها', 'هم', 'هما', 'هن', 'ك', 'كم', 'كما', 'كن', 'نا', 'ي')

# Hamzah as a combining mark → full hamzah letter (part of NFC composition, without touching the maddah ٓ)
HAMZA_COMPOSE = {
    '\u0627\u0654': '\u0623', '\u0627\u0655': '\u0625',
    '\u0648\u0654': '\u0624', '\u064a\u0654': '\u0626',
    # yā’ + hamzah below (Uthmani spelling يِٕ: ٱمۡرِيِٕۭ imri’in) = ئ with kasrah
    '\u064a\u0655': '\u0626',
    # ى + small hamzah = ئ
    '\u0649\u0654': '\u0626', '\u0649\u0655': '\u0626',
}

# Saktah (pause without breath; Ḥafṣ 18:1, 36:52, 75:27, 83:14); internal form: ࣝ U+08DD.
# Madinah: ۜ at the end of the word (مَنۡۜ); Indonesian Qur'an: ۜ at the start of the next word (مَنْ ۜرَاقٍ); NU:
# ࣝ.
# ۜ inside a word is the sīn sign (يَبۡصُۜطُ), not a saktah.
SAKTAH = '\u08DD'

# Function words written WITHOUT any ḥarakah whose reading is certain (no other word has the same letters). A
# closed list that applies only when the word is completely unvocalised.
# Deliberately NOT included: من (min/man), إن/أن (in/inna/an/anna), ثم (tsumma/tsamma), علي (‘alī/‘alayya): the
# writing does not tell them apart.
GUNDUL_WORDS = {
    'في': 'فِي', 'لا': 'لَا', 'يا': 'يَا', 'على': 'عَلَى',
    'إلى': 'إِلَى', 'الى': 'إِلَى', 'عن': 'عَنْ', 'ما': 'مَا',
    'أو': 'أَوْ', 'او': 'أَوْ', 'قد': 'قَدْ', 'لم': 'لَمْ', 'لن': 'لَنْ',
    'هل': 'هَلْ', 'بل': 'بَلْ', 'إذا': 'إِذَا', 'اذا': 'إِذَا',
    'حتى': 'حَتَّى', 'مع': 'مَعَ', 'هو': 'هُوَ', 'هي': 'هِيَ',
}

# Persian/Urdu letters often used to type Arabic (Persian keyboard) → standard Arabic letters
PERSIAN_LETTERS = str.maketrans({
    'ی': 'ي',   # ی Farsi yeh → ي
    'ک': 'ك',   # ک keheh → ك
    'ہ': 'ه',   # ہ heh goal → ه
    'ھ': 'ه',   # ھ heh doachashmee → ه
    'ە': 'ة',   # ە ae → ة
})

# Extra waw: written but not read long after a hamzah with ḍammah — أُولَٰٓئِكَ ulā’ika, أُولُو ulū, أُولِي ulī.
# Letter skeleton (alif normalised). Closed list.
# وٰ (waw + dagger alif, waw without fatḥah) whose WAW is silent, a closed list from the Madinah Qur'an: صَلَوٰة
# ṣalāh, حَيَوٰة, زَكَوٰة, رِبَوٰا, غَدَوٰة, مِشۡكَوٰة, نَجَوٰة, مَنَوٰة, صَلَوٰتَكَ.
# Key = skeleton after any prefix (و ف ب ك ل أ, al-). Outside the list وٰ is read wā: Indonesian spelling
# السَّمٰوٰتِ samāwāt, اسْتَوٰى istawā, صَلَوٰتِهِمْ ṣalawātihim (plural; the singular is صَلٰوة).
WAW_DAGGER_SILENT = frozenset({'حيوة', 'صلوة', 'زكوة', 'ربوا', 'غدوة', 'مشكوة', 'نجوة', 'منوة', 'صلوتك'})

WAW_ZAIDA = frozenset({'اولئك', 'اولئكم', 'اولاء', 'اولات', 'اولو', 'اولوا', 'اولي'})
