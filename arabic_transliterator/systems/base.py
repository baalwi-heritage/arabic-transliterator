"""Parent class of all systems: decoding of the writing, reading rules, and the switches each system chooses.
"""

import copy
import functools
import json
import os
import re
from arabic_transliterator.arabic_constants import *
from arabic_transliterator.engine import tokenize, presplit_text, strip_harakat, is_arabic, is_harakat, is_alif_lam_akar


# Internal marker: the following Latin word is a proper name (capitalised in _process_line)
_NAME = '\x01'

_NAMES_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'proper_names.json')


def _load_names() -> frozenset:
    try:
        with open(_NAMES_PATH, encoding='utf-8') as fh:
            return frozenset(n.replace('\u0649', '\u064a') for n in json.load(fh)['nama'])
    except (OSError, ValueError, KeyError):
        return frozenset()


_ALL_NAMES = _load_names()
# A key without shaddah matches the letter skeleton only; a key with shaddah requires that shaddah
PROPER_NAMES = frozenset(n for n in _ALL_NAMES if TASYDID not in n)
PROPER_NAMES_SHADDA = {}
for _n in _ALL_NAMES:
    if TASYDID in _n:
        PROPER_NAMES_SHADDA.setdefault(_n.replace(TASYDID, ''), set()).add(_n)

# Internal markers for skipping the article
_SKIP  = '\x00AL\x00'   # moon letters: alif + lam already handled in the prefix
_SKIP1 = '\x00AL1\x00'  # sun letters: the assimilated consonant is already in the prefix


# Vowel marks and sukun — muqaṭṭa‘āt never carry any of them
_VOWEL_MARKS = (FATHAH, KASRAH, DHAMMAH, TANWIN_FAT, TANWIN_KAS, TANWIN_DHA,
                TANWIN_FAT_SEQ, TANWIN_KAS_SEQ, TANWIN_DHA_SEQ, SUKUN, SUKUN_UTH)


class BaseSystem:
    """Parent class of all transliteration systems. Guide: docs/adding-a-system.md.

    A subclass MUST define:
        system_id, display_name, CONSONANTS, TWO_CHAR, MAD,
        DIFTONG_WAW, DIFTONG_YA, LONG_VOWELS

    It chooses SWITCHES (the upper-case attributes below, each with its source).

    It MAY override these hooks, only when no switch is enough:
        pre_decode, format_alif_lam, format_partikel_al, format_muqattha, format_jalalah,
        jalalah_context, handle_tajwid, handle_ikhfa, handle_mad_gugur, handle_mad_shilah,
        post_process, get_diftong, get_mad, _tafkhim, _vowel_out, hamzah_latin, sep_before,
        MAD_CARRIER_EXTRA

    Do NOT override transliterate, decode, the _d_* steps, _process_segments, or _trans_word.
    """

    # -------------------------------------------------------------------------
    # IDENTITY — must be overridden
    # -------------------------------------------------------------------------
    system_id    = ''   # key string: 'baalwi', 'nahdliyyin', …
    display_name = ''

    # -------------------------------------------------------------------------
    # CONSONANT TABLE — must be overridden
    # -------------------------------------------------------------------------
    CONSONANTS = {}   # {arabic_char: latin_string}
    TWO_CHAR   = set()  # set of consonants written with two Latin letters (for hyphen rules)

    # -------------------------------------------------------------------------
    # LONG VOWELS — must be overridden
    # -------------------------------------------------------------------------
    # Format: {(short_vowel, lengthening_letter): long_vowel}
    MAD = {}

    # Long vowels as a tuple (for endswith checks)
    LONG_VOWELS = ('ā', 'ī', 'ū')

    # -------------------------------------------------------------------------
    # DIPHTHONGS — must be overridden
    # -------------------------------------------------------------------------
    DIFTONG_WAW = 'aw'
    DIFTONG_YA  = 'ay'

    # -------------------------------------------------------------------------
    # SWITCHES — override as the system requires
    # -------------------------------------------------------------------------
    ALIF_LAM_HYPHEN        = False  # al- (True) vs al (False)
    LPMQ_WAQF_BRACKET      = False  # raḥīm(i) in pause
    CAPITALIZE_FIRST       = True   # capitalise the first letter of the output
    CAPITALIZE_ARTICLE     = True   # False (ALA-LC Rule 18a, DMG): the article al-/as- stays lower case and the
                                    # capital goes to the next word
    AMBIG_SEP              = False  # hyphens that separate ambiguous digraphs (BaAlwi/English)
    SYAMSIYAH_ASSIMILATION = True   # assimilate the article to sun letters (False = ALA-LC)
    ALIF_WASHAL_ELISION    = True   # hamzat al-waṣl is dropped after a vowel (False = ALA-LC)

    # How inseparable particles (wa/fa/bi/li) join the next word:
    #   ''  = continuous style (space or joined): BaAlwi, LPMQ, etc.
    #   '-' = academic style (ALA-LC Rule 16b, IJMES, DMG Supplement §7): wa-ma'ahu, bi-hi, bi-ihtimām
    PREFIX_SEP = ''
    # Separator between a particle and the divine name: '' = joined (ALA-LC Rule 23: billāh, lillāh); '-' = DMG
    # Supplement §8 (li-llāhi)
    JALALAH_PREFIX_SEP = ''
    # Inseparable particles (single letters attached to the word); the academic systems treat fī/min/man/'an as
    # separate words
    INSEPARABLE_PARTICLES = frozenset({'wa', 'fa', 'bi', 'li', 'la', 'lil', 'ka'})
    IBN_SEPARATE = False
    # Iqlāb inside a word: unvowelled nūn + bā’ → m (ذَنْبٍ dzambin, أَنْبِيَاء ambiyā’). Between words it is
    # always applied.
    IQLAB_IN_WORD = False
    # Tanwīn before hamzat al-waṣl → nūn with kasrah (مُحَمَّدٍ النَّبِيِّ → muḥammadinin nabiyy)
    TANWIN_WASHAL_NUN = False
    # Hyphens ONLY prevent misreading:
    #   (a) before a two-letter consonant with a vowel, after a vowel — ka-tsīrā, hā-dzā (strip_ok)
    #   (b) between two consonants that would read as another two-letter consonant
    #       (s+h → sh, t+s → ts, d+z → dz, n+y → ny, n+g → ng …) — as-hal, dun-yā
    #   (c) inside a doubled two-letter consonant — ath-thās, mukh-khaw
    # They do not mark syllables: asyhadu, wajhihī, maryam have no hyphen.
    HYPHEN_MISREAD_ONLY = False
    # Capitals for the proper names in data/proper_names.json (the first letter of the resulting Latin word: ‘abdil
    # Muth-thalib, Al‘aydarūs at the start of a sentence)
    CAPITALIZE_NAMES = False
    PARTICLE_MAD_GUGUR = False
    # An assimilated lām with shaddah keeps its hyphen: ṣirāṭal-lażīna, al-lażīna (LPMQ)
    ALLADZI_HYPHEN = False
    # A doubled two-letter consonant is split by a hyphen: ath-thās (False = LPMQ: yasysyaqqaqu)
    TASYDID_DIGRAPH_HYPHEN = True
    # Vocative «yā» written joined in Uthmani spelling (يَٰٓأَيُّهَا, يَٰقَوۡمِ) is separated: yā ayyuhā, yā qaumi
    # (LPMQ). Off: one word (yā’ayyuhā).
    VOCATIVE_YA_SPLIT = False
    # Vocative «yā» + the divine name stay two words: yā Allāhu. Off: merged (yallāhu).
    YA_JALALAH_SPLIT = False
    # Waqf mu‘ānaqah ۛ (a pair): pause at the SECOND sign and skip the first (LPMQ, as on quran.kemenag.go.id: lā
    # raiba fīh(i), hudal). Off: both signs are ignored.
    WAQF_MUANAQAH = False
    # Idghām mutajānisain/mutaqāribain (LPMQ Pedoman Tajwid Transliterasi 2007 §B.5–6): an unvowelled letter
    # merges into the next — qat tabayyana, ujībad da‘watukumā, iẓ ẓalamū, arattum, basatta, irkam ma‘anā,
    # nakhlukkum, qur rabbi, bar rāna. Closed list of pairs.
    IDGHAM_MUTAJANISAIN = False
    # Also a hyphen between a two-letter consonant and a following identical letter: khasy-yah (not khasyyah;
    # LPMQ, as on quran.kemenag.go.id)
    HYPHEN_DIGRAPH_SAME_NEXT = False
    # A hamzah after a word-initial article is not written: al-arḍ (not al-’arḍ) — LPMQ, Nahdliyyin
    ARTICLE_HAMZA_HIDDEN = False
    # Relative pronouns (الَّذِي, الَّتِي, …) never take a hyphen after a particle: walladzîna (Nahdliyyin, as on
    # NU Online). Off: wal-ladzîna.
    MAUSHUL_NO_HYPHEN = False
    # bi/li + a word beginning with hamzah are joined and the hamzah is written: bi'âyâtî, li'âdama (Nahdliyyin)
    PARTICLE_HAMZA_JOIN = False
    # Interrogative hamzah + a word beginning with hamzah are separated: ءَأَنذَرۡتَهُمۡ a andzartahum, أَئِذَا a
    # idzâ (Nahdliyyin)
    ISTIFHAM_HAMZA_SPLIT = False
    # Nahdliyyin hyphens against misreading: unvowelled letter + vowelled h (min-hâ, tundzir-hum), n-y (dun-yâ),
    # sy-y (khasy-yah)
    HYPHEN_BEFORE_H = False
    HYPHEN_H_KONFLIK = False
    HYPHEN_NY = False
    # Separator for two letters that could read as one (t+h, d+h, k+h, s+h, g+h): '' = the default hyphen; 'ʹ' =
    # the prime of ALA-LC Rule 21(a) (Adʹham, akramatʹhā)
    DIGRAPH_PRIME = ''
    # No separator at all (IJMES: Adham, akramathā)
    NO_DIGRAPH_SEP = False
    # Initial hamzat al-qaṭʿ is written: ʾislām, ʾīwān, ʾāmana (DMG Supplement 2025 §1)
    INITIAL_HAMZA_WRITTEN = False
    # An article or hamzat al-waṣl elided after a vowel is written as a separate word: fī l-ġurfa, bi-smi llāhi
    # r-raḥmāni (DMG Supplement §2/§11). Off: joined (fil-, -llāhi).
    WASHAL_SPACED = False
    # Doubled yāʾ/wāw before tāʾ marbūṭa → īy / ūw: al-ḥanafīya, nubūwa (DMG Supplement §6)
    NISBA_TA_LONG = False
    # bi/li/la + pronoun suffix are written with PREFIX_SEP: bi-hi, la-hum (ALA-LC Rule 16b, 13)
    PREFIX_PRONOUN_SPLIT = False
    # The divine name merges with a preceding separate word ending in a vowel (ṣallallāhu).
    # False = ALA-LC Rule 13/23: ṣallá Allāh (merges only with bi/li: billāh, lillāh)
    JALALAH_MERGE_WORD = True
    # بِسْمِ اللَّهِ is always «bismillāh», even with JALALAH_MERGE_WORD off (ALA-LC Rule 23)
    BISMILLAH_MERGE = False
    # The particles bi/li/fa that are also split before an ordinary word (besides the article, hamzah, لا, and the
    # divine name): bi raḥmatika (BaAlwi), bi-raḥmatika (ALA-LC 16b, IJMES, DMG §7), fa zâdahum (NU). Empty =
    # joined (Kemenag: biraḥmatika). Root letters are recognised from the writing and data/particle_like_roots.json.
    PARTICLE_SPLIT = frozenset()
    # Bibliographic and academic systems:
    TANWIN_WRITTEN = True     # False: tanwīn is not written — ALA-LC Rule 12, IJMES, DIN 31635 (an/in/un → a/i/u)
    TAJWID_CROSS = True       # False: no tajwīd across words (idghām, iqlāb, ikhfā’) — ALA-LC, IJMES, DMG
    MAD_GUGUR = True          # False: long vowels are not shortened before hamzat al-waṣl — ALA-LC, IJMES, DMG
    # Function words (skeletons) that stay joined to bi/li despite PARTICLE_SPLIT: BaAlwi limā, liman, bimā
    PARTICLE_FUSED = frozenset()
    # Special Ḥafṣ readings, only where the SIGN is written:
    IMALAH_VOWEL = ''         # imālah ۪: ā → this vowel (BaAlwi ē, Kemenag ê); '' = stays ā (academic systems)
    SIN_SAD_MARK = False      # ص marked with a small س (ۜ/ۣ) is read س: yabsuṭu, basṭah (Ḥafṣ, Kemenag); NU Online: ص
    # ۖ (ṣalā: pausing allowed, continuing preferred) is read on without a comma. False = pause, as at ۚ (Kemenag
    # Latin text)
    WAQF_SALI_LANJUT = True
    # Mad ṣilah: the pronoun hā’ is lengthened between two vowelled letters (bihī, lahū). False = ALA-LC, IJMES
    # (no such rule): bi-hi, la-hu; the ṣilah signs (بِهِۦ, لَهُۥ) are ignored too.
    MAD_SHILAH = True
    # Saktah: the preceding word is read in pause, without tajwīd across words (man rāq, not «mar rāq»). Written
    # as ' ' = no sign (NU Online) or '…' = Kemenag (man…rāq).
    SAKTAH_SEP = ' '
    WAQF_SHILAH_GUGUR = True

    # =========================================================================
    # PUBLIC API
    # =========================================================================

    # ٗ (U+0657) and ٖ (U+0656): in the Madinah Qur'an, sequential tanwīn (هُدٗى, طَعَامٖ); in the Indonesian
    # Qur'an (Kemenag/NU), inverted ḍammah ū and standing kasrah ī (اِنَّهٗ, بِهٖ).
    # Decided by the position in the word itself:
    #   ٗ is tanwīn if followed by alif/ى, or at the end of a word on ة/ء; otherwise ū.
    #   ٖ is tanwīn if at the end of a word on a letter other than ه, or on ي with shaddah/hamzah; otherwise ī.
    _INDO_EXCEPT = {'\u0657': {'فأوا': 'indo'}, '\u0656': {'متشبه': 'madinah'}}

    @classmethod
    def indonesian_long_marks(cls, text: str) -> str:
        """ٗ/ٖ of the Indonesian Qur'an → ُۥ / ِۦ (long vowels); Madinah tanwīn is left as it is."""
        if '\u0656' not in text and '\u0657' not in text:
            return text

        def is_letter(c):
            return '\u0621' <= c <= '\u064A' or c == '\u0671'

        def fix_word(m):
            w = m.group(0)
            skel = ''.join(c for c in w if '\u0621' <= c <= '\u064A')
            out = []
            for k, c in enumerate(w):
                if c not in ('\u0656', '\u0657'):
                    out.append(c); continue
                j = k - 1
                while j >= 0 and not is_letter(w[j]):
                    j -= 1
                base = w[j] if j >= 0 else ''
                shadda = '\u0651' in w[j + 1:k]
                hamza_mark = '\u0654' in w[j + 1:k] or '\u0655' in w[j + 1:k]   # يٕ = ئ (ٱمۡرِيٕٖ)
                nxt = next((x for x in w[k + 1:] if is_letter(x)), '')
                exc = cls._INDO_EXCEPT[c].get(skel)
                if c == '\u0657':
                    madinah = nxt in ('\u0627', '\u0649') or (not nxt and base in ('\u0629', '\u0621'))
                else:
                    madinah = (not nxt and (base not in ('\u0647', '\u064A')
                                            or (base == '\u064A' and (shadda or hamza_mark))))
                if exc:
                    madinah = exc == 'madinah'
                if madinah:
                    out.append(c)
                elif c == '\u0657':
                    out.append('\u064F\u06E5')     # ḍammah + small wāw = ū (لَهُۥ)
                else:
                    out.append('\u0650\u06E6')     # kasrah + small yā’ = ī (بِهِۦ)
            return ''.join(out)

        return re.sub(r'[\u0621-\u065F\u0670-\u06ED\u0640\u0671\u08D3-\u08FF]+', fix_word, text)

    @staticmethod
    def canonical_marks(text: str) -> str:
        # Canonical spelling: equivalent forms (mark order, NFC or not, Qur'anic or ordinary sukun) become one, so
        # the reading rules need only one path.
        # Mark order: NFC reorders marks (fatḥah before shaddah, small hamzah after the vowel), and text copied
        # from web pages is often NFC. The shaddah and small hamzah are moved back next to their letter, also
        # across Qur'anic signs (نَبَإِ۟ى Kemenag = نَبَإِ۟ى NFC).
        text = re.sub('([\u064B-\u0650\u0652\u08F0-\u08F2]+)\u0651', '\u0651\\1', text)
        text = re.sub('([\u064B-\u0652\u0670\u06D6-\u06ED\u08F0-\u08F2]+)([\u0654\u0655])', '\\2\\1', text)
        # Small Qur'anic signs (ۜ, ۟, …) between a letter and its vowel are moved after the vowel
        text = re.sub('([\u06D6-\u06DC\u06DF\u06E0\u06E2-\u06E4\u06E7\u06E8\u06EA-\u06ED]+)([\u064B-\u0652\u08F0-\u08F2]+)', '\\2\\1', text)
        # A letter with a vowel is always read: the «not read» signs (۟ ۠) attached to it belong to its carrier
        # and are dropped
        text = re.sub('(?<=[\u064B-\u0650])[\u06DF\u06E0]', '', text)
        # Qur'anic sukun ۡ on a consonant = ordinary sukun ْ. On ا/و/ي it is left alone: in Madinah spelling ْ
        # there marks an unread letter (قَالُواْ), while ۡ is a sukun (قَوۡم).
        text = re.sub('([\u0621-\u0626\u0628-\u063A\u0641-\u0647][\u0654\u0655]?)\u06E1', '\\1\u0652', text)
        # آ and ا + ٓ are equivalent (NFC always composes them, also across a dagger alif: رَآٰ) → one form آ; its
        # reading is decided by the maddah rules. Except the alif after the plural wāw: the maddah belongs to ū
        # and the alif is silent.
        # ۤ (small maddah) on a lengthening letter that is read long — fatḥah+ا, ḍammah+و, kasrah+ي — = maddah ٓ
        # (Indonesian Qur'an: جَاۤءَ, الضَّاۤلِّيْنَ). Elsewhere it is not read: Madinah uses it as a sajdah sign
        # at the end of a word (يَسۡجُدُونَۤ, خَرُّواْۤ, سُجَّدٗاۤ).
        text = re.sub('((?:\u064E\u0651?|\u0651\u064E)\u0627|\u064F\u0648\u0652?|\u0650\u064A\u0652?)\u06E4',
                      '\\1\u0653', text)
        # Maddah ٓ after another vowel or sign on the same letter (NFC: ه ٖ ٓ; Kemenag: ه ٓ ٖ)
        text = re.sub('\u0653([\u064B-\u0652\u0656\u0657\u065E\u06E5\u06E6]+)', '\\1\u0653', text)
        text = re.sub('\u0627(\u0670+)\u0653', '\u0627\u0653\\1', text)
        text = re.sub('\u0627\u0670(?!\u0653)', '\u0622', text)
        text = re.sub('(\u064F\u0648\u0652?)(?:\u0622|\u0627\u0653)', '\\1\u0627', text)
        text = text.replace('\u0627\u0653', '\u0622')
        return text

    # Shared decoding steps for all systems, in order. Each step: Arabic text → Arabic text in canonical form.
    # Systems do not override them; system-specific decoding goes through switches (_d_saklar_sistem) or
    # pre_decode.
    DECODE_STEPS = (
        '_d_alas_waqaf',
        '_d_huruf_persia',
        '_d_urutan_tanda',
        '_d_tanda_indonesia',
        '_d_tanda_mushaf',
        '_d_hamzah_gabung',
        '_d_tatweel',
        '_d_ketik_lama',
        '_d_saklar_sistem',
        '_d_alif_madd',
        '_d_ligatur',
        '_d_kata_tetap',
    )

    def decode(self, text: str) -> str:
        """Arabic text → the canonical form read by the engine (the system's pre_decode + DECODE_STEPS). For
        testing and tracing.
        """
        text = self.pre_decode(text)
        for step in self.DECODE_STEPS:
            text = getattr(self, step)(text)
        return text

    def transliterate(self, text: str) -> str:
        """Main entry point: Arabic text → Latin."""
        if not text:
            return ''
        text = self.decode(text)

        # Each line is processed separately (a line break is a pause)
        lines = text.split('\n')
        processed = []
        for line in lines:
            if not line.strip():
                processed.append('')
                continue
            result = self._process_line(line)
            processed.append(result)
        return '\n'.join(processed)

    def _d_alas_waqaf(self, text: str) -> str:
        """Remove ە (U+06D5), the glyph base of Indonesian pause signs (before Persian letters: ە → ة)."""
        # ە (U+06D5) right before a pause sign is the glyph base of that sign (Indonesian Qur'an عَلَيْهِمْ ەۙ),
        # not a letter; done before PERSIAN_LETTERS, which maps ە → ة
        text = re.sub('\u06D5(?=[\u06D6-\u06DC])', '', text)
        return text

    def _d_huruf_persia(self, text: str) -> str:
        """Persian/Urdu letters → Arabic letters."""
        # Persian/Urdu keyboard letters → Arabic letters
        text = text.translate(PERSIAN_LETTERS)
        return text

    def _d_urutan_tanda(self, text: str) -> str:
        """Canonical marks: NFC order, Qur'anic sukun, آ = ا + ٓ (see canonical_marks)."""
        text = self.canonical_marks(text)
        return text

    def _d_tanda_indonesia(self, text: str) -> str:
        """ٗ/ٖ of the Indonesian Qur'an = ū/ī; Madinah tanwīn is left as it is."""
        text = self.indonesian_long_marks(text)
        return text

    def _d_tanda_mushaf(self, text: str) -> str:
        """Special Qur'anic signs: small mīm after a tanwīn alif, open tanwīn, ࣖ, connecting nūn (ࣙ NU, ِۨ
        Kemenag), small nūn ۨ, imālah ۪, tashīl ۬, saktah. All apply only where the sign is written.
        """
        # A small iqlāb mīm written after the alif/ى of a tanwīn (Indonesian Qur'an اَبَدًاۢ, قَاۤىِٕمًاۢ) belongs
        # to the letter with the tanwīn, as in Madinah قَآئِمَۢا
        text = re.sub('([\u064B\u0657])([\u0627\u0649])([\u06E2\u06ED])', '\\1\\3\\2', text)
        # Standard Unicode open tanwīn (U+08F0–08F2) = Madinah sequential tanwīn (ٗ ٖ ٞ); done after
        # indonesian_long_marks because these never mean ū/ī
        text = text.translate({0x08F0: '\u0657', 0x08F1: '\u065E', 0x08F2: '\u0656'})
        # ࣖ (U+08D6, small ‘ayn in the Indonesian Qur'an) marks the end of a rukū‘ and is not read
        text = text.replace('\u08D6', '')
        # U+08E2 (disputed end of verse) = ۝ end of verse
        text = text.replace('\u08E2', '\u06DD')
        # ࣙ (U+08D9, small nūn with kasrah, NU) on hamzat al-waṣl means the previous word has tanwīn: نُوْحُ
        # اࣙبْنَهٗ = نُوْحٌ ابْنَهٗ. The tanwīn is restored and read according to the system's switches.
        # NU also uses U+10EFB (not in Unicode 16) in the same place: جَمِيْعًا ا𐻻لَّذِيْ; it is treated as ࣙ
        text = text.replace('\U00010EFB', '\u08D9')
        text = re.sub('([\u064E\u064F\u0650])([\u06D6-\u06ED]*\\s+)\u0627\u08D9',
                      lambda m: {'\u064E': '\u064B', '\u064F': '\u064C', '\u0650': '\u064D'}[m.group(1)]
                      + m.group(2) + '\u0627', text)
        text = text.replace('\u08D9', '')
        text = re.sub('([\u064E\u064F\u0650])([\u06D6-\u06ED]*\\s+)\u0650?\u06E8(?=\u0627)',
                      lambda m: {'\u064E': '\u064B', '\u064F': '\u064C', '\u0650': '\u064D'}[m.group(1)]
                      + m.group(2), text)
        # ۨ inside a word = an extra nūn written small: نُـۨجِي nunjī
        text = re.sub('([\u0621-\u064A][\u064B-\u0652]*)\u0640?\u0652?\u06E8', '\\1\u0646\u0652', text)
        text = re.sub('\u0650?\u06E8', '', text)    # a leftover small nūn at the start of a word
        # Imālah: ۪ on a letter → its long vowel is inclined (majrēhā). Canonical form: letter + fatḥah + dagger
        # alif + ۪, without the carrier ى — Madinah مَجۡر۪ىٰهَا = Indonesian Qur'an مَجْرٰ۪ىهَا
        text = re.sub('([\u0621-\u064A])[\u064E\u0670]*\u06EA\u0649\u0670?', '\\1\u064E\u0670\u06EA', text)
        # Tashīl: an alif marked ۬ after hamzah with fatḥah = a second hamzah (softened, not written differently):
        # ءَا۬عۡجَمِيّٞ / ءَاَ۬عْجَمِيٌّ = ءَ + أَعْجَمِيّ → a’a‘jamiyy
        text = re.sub('(?<=[\u0621\u0623]\u064E)\u0627\u064E?\u06EC', '\u0623\u064E', text)
        # Saktah → one free-standing sign (see SAKTAH in arabic_constants)
        text = re.sub('\u06DC(?=\\s|$)|(?:(?<=\\s)|^)\u06DC', ' ' + SAKTAH + ' ', text)
        text = re.sub('\\s*' + SAKTAH + '\\s*', ' ' + SAKTAH + ' ', text)
        # a saktah right at the end of a verse or sentence (18:1 عِوَجَاۜ ١, 69:28) = ordinary pause → sign
        # dropped
        text = re.sub(' ' + SAKTAH + ' (?=[\u0660-\u0669\u06F0-\u06F90-9\u06D6-\u06DD\ufd3e\ufd3f.,;:!?\u060c\u061b\u061f]|$)', ' ', text)
        return text

    def _d_hamzah_gabung(self, text: str) -> str:
        """ا/و/ي/ى + small hamzah → full hamzah letter (as in NFC)."""
        # Combining hamzah (ا/و/ي + U+0654, ا + U+0655) → full hamzah letter, as in NFC. The maddah ٓ is
        # deliberately NOT composed.
        for dec, com in HAMZA_COMPOSE.items():
            text = text.replace(dec, com)
        return text

    def _d_tatweel(self, text: str) -> str:
        """Tatweel that carries a mark."""
        # Tatweel that carries a mark (Uthmani): ـَٔ = hamzah above a seat → vowelled ء; other marks after a
        # tatweel belong to the previous letter
        text = re.sub('\u0640([\u064B-\u0652]*)[\u0654\u0655]', '\u0621\\1', text)   # also ـِٕ (الصّٰبِـِٕيْنَ)
        # this new ء is a consonant: its Qur'anic sukun ۡ is unified as in canonical_marks (ٱسۡتَـٔۡذَنَكَ)
        text = text.replace('\u0621\u06E1', '\u0621\u0652')
        text = re.sub('\u0640+(?=[\u064B-\u065F\u0670\u06D6-\u06ED])', '', text)
        return text

    def _d_ketik_lama(self, text: str) -> str:
        """Older typing, word-processor, and Indonesian Qur'an spellings → canonical form (before particles are
        split).
        """
        # Older typing habits (common on Indonesian and Egyptian sites and books), decoded for all systems before
        # particles are split.
        # - ى after kasrah = yā’
        text = re.sub('(?<=\u0650)\u0649(?!\u0670)', '\u064A', text)
        text = re.sub('(?<=\u0650\u0651)\u0649(?!\u0670)', '\u064A', text)
        text = re.sub('(?<=\u0651\u0650)\u0649(?!\u0670)', '\u064A', text)
        text = re.sub('((?:^|(?<=\\s))(?:[\u0648\u0641\u0628\u0643][\u064E\u0650]?)?[\u0627\u0671]\u0652?\u0644)(?=\u0627[\u064E-\u0650])',
                      '\\1\u0652', text)
        # - vowel/shaddah of lām-alif typed on the alif (لاَ, إِلاَّ) → belongs to the lām
        text = re.sub('\u0644\u0627([\u064E\u0651]+)(?![\u064B-\u0652])', '\u0644\\1\u0627', text)
        # a lām with shaddah before alif always has fatḥah (اِلاّ illā — the fatḥah is often not typed)
        text = text.replace('\u0644\u0651\u0627', '\u0644\u0651\u064E\u0627')
        # - article alif with sukun (اْل) = ordinary hamzat al-waṣl (only before lām: in Uthmani spelling اْ marks
        #   an unread alif, e.g. ثَمُودَاْ)
        text = text.replace('اْل', 'ال')
        # - a vowelled alif INSIDE a word = hamzat al-qaṭ‘ (a long alif never has a vowel and hamzat al-waṣl never
        #   stands inside a word): Indonesian Qur'an or typed بِاَسْمَاۤءِ, لَاَنْتُمْ, سَاَلَ, الْاَرْضِ,
        #   اْلاَرْضِ = بِأَسْمَاءِ, لَأَنْتُمْ, سَأَلَ, الْأَرْضِ. At the start of a word it is left alone: it
        #   may be hamzat al-waṣl (اِهْدِنَا).
        text = re.sub('([\u0621-\u064A\u0671][\u064B-\u0653\u0670\u06D6-\u06ED]*)\u0627(?=([\u064E-\u0650]))',
                      lambda m: m.group(1) + ('\u0625' if m.group(2) == '\u0650' else '\u0623'), text)
        # - a vowelled alif at the START of a word = hamzat al-qaṭ‘ when the writing makes it certain (DMG writes
        #   initial hamzah: اَبَدًا = أَبَدًا ʾabadā, اِلٰهَ = إِلَٰهَ ʾilāha, اُولٰۤىِٕكَ ʾulāʾika). Hamzat
        #   al-waṣl never has fatḥah (the article اَلْ has its own path) and is always followed by an unvowelled
        #   letter: اِ/اُ + unvowelled letter (اِهْدِنَا ihdinā, but also إِسْلَام) or + shaddah on an assimilated
        #   letter (اِتَّقُوا) stays ambiguous and is left alone.
        text = re.sub('(?<![\u0600-\u06FF])\u0627([\u064E-\u0650])(?=([\u0621-\u064A])([\u064B-\u0653\u0670]*))',
                      self._alif_awal_qatha, text)
        return text

    @staticmethod
    def _alif_awal_qatha(m) -> str:
        vokal, huruf, tanda = m.group(1), m.group(2), m.group(3)
        if (huruf == '\u0644' and vokal == '\u064E'
                and ('\u0651' in tanda or not re.search('[\u064E-\u0650\u0670]', tanda))):
            # اَلْفَ, اَلْقٰى, اَلْوَانُهٗ: the lām is a root letter according to the closed list; otherwise the
            # article اَلْ / اَلَّ
            kata = re.match('[\u0610-\u061A\u0621-\u065F\u0670-\u06D3\u06D6-\u06ED]+', m.string[m.start():]).group(0).replace('\u0622', '\u0627')
            return '\u0623' + vokal if is_alif_lam_akar(kata) else m.group(0)
        if vokal == '\u064E':
            return '\u0623' + vokal
        if not tanda and huruf in '\u0648\u064A':
            return ('\u0625' if vokal == '\u0650' else '\u0623') + vokal   # + lengthening letter: اُولٰۤىِٕكَ, اِيْمَان
        if '\u0652' in tanda or '\u06E1' in tanda or not tanda:
            return m.group(0)                                    # followed by an unvowelled letter: ambiguous
        if '\u0651' in tanda and huruf in 'تثدذزسصضطظ':
            return m.group(0)                                    # اِتَّقُوا: assimilation in the pattern ifta‘ala
        return ('\u0625' if vokal == '\u0650' else '\u0623') + vokal

    def _d_saklar_sistem(self, text: str) -> str:
        """Decoding that depends on the system's SWITCHES (ص marked with س, ṣilah, particle + pronoun, vocative yā,
        interrogative hamzah, mu‘ānaqah).
        """
        if self.SIN_SAD_MARK:
            # ص marked with a small س (Madinah ۜ above, Indonesian Qur'an ۣ below) is read س: وَيَبۡصُۜطُ yabsuṭu
            text = re.sub('\u0635([\u064B-\u0652\u06E1]*)[\u06DC\u06E3]([\u064B-\u0652\u06E1]*)',
                          lambda m: '\u0633' + (m.group(1) + m.group(2)).replace('\u06E1', '\u0652'), text)
        if not self.MAD_SHILAH:
            # The ṣilah signs (ۥ ۦ, also ٗ ٖ of the Indonesian Qur'an converted above) on the pronoun ه, together
            # with the maddah ٓ that belongs to them: بِهِۦٓ إِلَّا bi-hi illā
            text = re.sub('(\u0647[\u064F\u0650])[\u06E5\u06E6]\u0653?(?=[\u06D6-\u06DC]*(?![\u0600-\u06FF]))', '\\1', text)
        if self.PREFIX_PRONOUN_SPLIT:
            text = re.sub('(?<![\u0600-\u06FF])([\u0628\u0644][\u064E\u0650])([\u0647\u0643\u0646][\u064B-\u0652\u0627\u0645\u0646\u0647]*)(?![\u0600-\u06FF])',
                          lambda m: (m.group(1) + ' ' + m.group(2)
                                     if strip_harakat(m.group(2)) in DHAMIR_SUFFIX
                                     and not (strip_harakat(m.group(2)) == 'كن' and '\u0651' not in m.group(2))
                                     else m.group(0)), text)
        if self.VOCATIVE_YA_SPLIT:
            # يَٰ Madinah = يٰ Indonesian Qur'an (dagger alif without fatḥah); the rest must be vocalised so that
            # the muqaṭṭa‘āt يٰسۤ (Yā Sīn) are not split
            text = re.sub('(?<![\u0600-\u06FF])\u064A\u064E?\u0670\u0653?(?=[\u0621-\u064A\u0671][^\\s]*[\u064B-\u0652])',
                          '\u064A\u064E\u0627 ', text)
        if self.ISTIFHAM_HAMZA_SPLIT:
            text = re.sub('(?<![\u0600-\u06FF])([\u0621\u0623]\u064E)(?=[\u0621\u0623\u0625\u0626])',
                          '\\1 ', text)
            # initial hamzah of the second word on a yā’ seat → hamzah below alif (same reading)
            text = re.sub('(?<=[ءأ]َ )ئ', 'إ', text)
            # Interrogative hamzah + fa/wa: أَفَلَا a fa lâ, أَوَلَمْ a wa lam (NU Online). Not for root words:
            # the rest begins with ا/ى/ي or is shorter than two letters (أَفَاضَ afâdla, أَوَى awâ, أَفَلَ afala),
            # or is listed in ISTIFHAM_FA_WA_AKAR (أَفَضْتُمْ, أَفَلَتْ)
            text = re.sub('(?<![\u0600-\u06FF])([\u0621\u0623\u0627]\u064E)([\u0641\u0648]\u064E)(\\S+)',
                          lambda m: (m.group(0)
                                     if (strip_harakat(m.group(0)).replace('\u0623', '\u0627') in ISTIFHAM_FA_WA_AKAR
                                         or len(strip_harakat(m.group(3))) < 2
                                         or strip_harakat(m.group(3))[0] in '\u0627\u0649\u064A\u0622')
                                     else m.group(1) + ' ' + m.group(2) + ' ' + m.group(3)), text)
        if self.WAQF_MUANAQAH:
            text = '\n'.join(self._muanaqah(ln) for ln in text.split('\n'))
        return text

    def _d_alif_madd(self, text: str) -> str:
        """آ / alif + maddah: interrogative hamzah + article, long vowels, آ inside a word, article + hamzat
        al-waṣl with kasrah.
        """
        # Interrogative hamzah + article before a sun letter.
        # Interrogative hamzah + the divine name: Madinah ءَآللَّهُ = Indonesian Qur'an ءٰۤاللّٰهُ (10:59, 27:59)
        # → one form
        text = re.sub('[\u0621\u0623]\u064E\u0622\u0644\u0644\u0651\u064E?\u0670?(?=\u0647)',
                      '\u0621\u0670\u06E4\u0627\u0644\u0644\u0651\u0670', text)
        # آ = hamzah + alif of the article, whose lām merges into the next letter with shaddah (not the divine
        # name, see above)
        text = re.sub('(\u0622|\u0627\u0653)\u0644[\u0652\u06E1]?(?=[\u062A-\u0638\u0644\u0646][\u064B-\u0650]?\u0651)'
                      '(?!\u0644[\u064B-\u0650]?\u0651[\u064B-\u0650\u0670]*\u0647)',
                      '\\1', text)

        text = re.sub('(?:(?<=\u064E)|(?<=\u064E\u0651))\u0622'
                      '(?=[\u0621\u0623\u0624\u0625\u0626]|[\u0648\u064A][\u0654\u0655]|\u0627[\u064E-\u0650]|[\u06D6-\u06ED]*(?:[^\u0621-\u0652\u0670-\u06ED]|$)'
                      '|[\u0621-\u064A][\u064B-\u0650]*[\u0651\u0652\u06E1])',
                      '\u0627\u0653', text)
        # لآ on its own (no vowel) = lā with maddah, not «l’ā»
        text = re.sub('(?<![\u0600-\u06FF])\u0644\u0622(?![\u0600-\u06FF])', '\u0644\u064E\u0627', text)
        # آ inside a word = hamzah + ā, except لآ (lā with maddah) on its own.
        text = re.sub('(?<=[\u0621-\u0652])\u0622', '\u0623\u064E\u0627', text)
        text = re.sub('(?<![\u0600-\u06FF])\u0644([\u064E]?)\u0623\u064E\u0627(?![\u0600-\u06FF])',
                      '\u0644\\1\u0622', text)

        # Article + hamzat al-waṣl with kasrah on the lām (الِاسْمُ, Uthmani ٱلِٱسۡمُ) = الْاِسْمُ: al-ism
        text = re.sub('([\u0627\u0671]\u0644)\u0650([\u0627\u0671])(?![\u064B-\u0652])',
                      '\\1\u0652\u0671\u0650', text)
        return text

    def _d_ligatur(self, text: str) -> str:
        """Ligatures → letters; tanwīn fatḥ typed on the alif."""
        # Expand ligatures
        for lig, exp in ARABIC_LIGATURES.items():
            text = text.replace(lig, exp)
        # Tanwīn fatḥ typed ON the alif (ـاً, common in word processors) → on the previous letter (ـًا): رَوِيّاً
        # → رَوِيًّا
        text = re.sub(r'([\u0621-\u064A][\u064B-\u065F\u0670]*)\u0627\u064B', '\\1\u064B\u0627', text)
        return text

    def _d_kata_tetap(self, text: str) -> str:
        """Unvocalised function words with a certain reading; long alif that is not written (IMPLICIT_ALIF)."""
        # Unvocalised function words with a certain reading
        text = re.sub(r'(?<![\u0600-\u06FF])[\u0621-\u064A]+(?![\u0600-\u06FF])',
                      lambda m: GUNDUL_WORDS.get(m.group(0), m.group(0)), text)
        # Long alif that is not written (هَذَا → hā-dzā, إِلَهَ → ilāha)
        text = re.sub(r'[\u0600-\u06FF]+', lambda m: self._implicit_alif(m.group(0)), text)
        return text


    def pre_decode(self, text: str) -> str:
        """Per-system hook BEFORE the shared decoding (ALA-LC: ىٰ and tanwīn on ى; DMG: بِسْمِ = bi + ismi).
        Default: does nothing.
        """
        return text


    def get_cons(self, char: str) -> str:
        """Arabic letter → its Latin form."""
        if char in self.CONSONANTS:
            return self.CONSONANTS[char]
        # Fallback for special characters: hamzah carriers follow the system's ء
        hamzah_lat = self.CONSONANTS.get(HAMZA, '\u2019')
        FALLBACK = {
            ALIF_MAQSU:      '',
            ALIF_MAD:        '',
            YA_HAMZA:        hamzah_lat,
            WAW_HAMZA:       hamzah_lat,
        }
        return FALLBACK.get(char, '')

    def get_vowel_short(self, harakat: list) -> str | None:
        """Short vowel of a set of marks.
        Returns 'a'|'i'|'u'|'an'|'in'|'un'|''|None|'SILENT'|'SILENT_SUKUN'
        """
        v = self._vowel_of_marks(harakat)
        if not self.TANWIN_WRITTEN and v in ('an', 'in', 'un'):
            return v[0]
        return v

    def _vowel_of_marks(self, harakat: list) -> str | None:
        if not harakat:
            return None
        if IMALAH_MARK in harakat and self.IMALAH_VOWEL:
            return self.IMALAH_VOWEL
        hl = harakat

        if RECTANGULAR_ZERO in hl or ROUND_ZERO in hl:
            return 'SILENT'
        if SUKUN in hl and len(hl) == 1:
            return 'SILENT_SUKUN'
        # Small Uthmani lengthening letters → long vowel in the system's form
        if SUPERSCRIPT_ALIF in hl:
            return self.MAD.get(('a', ALIF), 'ā')
        if SMALL_WAW in hl:
            return self.MAD.get(('u', WAW), 'ū')
        if SMALL_YEH in hl or SMALL_HIGH_YEH in hl:
            return self.MAD.get(('i', YA), 'ī')
        if SMALL_HIGH_MEEM in hl or SMALL_LOW_MEEM in hl:
            v = None
            # Tanwīn + small mīm (سَمِيعُۢ / سَمِيعٌۢ): the tanwīn vowel stays
            if FATHAH in hl or TANWIN_FAT in hl or TANWIN_FAT_SEQ in hl:  v = 'a'
            elif KASRAH in hl or TANWIN_KAS in hl or TANWIN_KAS_SEQ in hl: v = 'i'
            elif DHAMMAH in hl or TANWIN_DHA in hl or TANWIN_DHA_SEQ in hl: v = 'u'
            # Small mīm = iqlāb sign: read m only in systems that apply iqlāb (through their handle_tajwid).
            # Systems without tajwīd (ALA-LC, IJMES, DMG) keep nūn/tanwīn.
            if not self._applies_iqlab():
                return (v + 'n') if v else ''
            return (v + 'm') if v else 'm'
        if MADDAH_ABOVE in hl:
            return self.MAD.get(('a', ALIF), 'ā')

        return {
            FATHAH: 'a', KASRAH: 'i', DHAMMAH: 'u',
            TANWIN_FAT: 'an', TANWIN_KAS: 'in', TANWIN_DHA: 'un',
            TANWIN_FAT_SEQ: 'an', TANWIN_KAS_SEQ: 'in', TANWIN_DHA_SEQ: 'un',
            SUKUN: '', SUKUN_UTH: '',
        }.get(hl[0], '')

    def _applies_iqlab(self) -> bool:
        """Whether this system applies iqlāb (asks its own handle_tajwid)."""
        if not hasattr(self, '_iqlab_cache'):
            self._iqlab_cache = self.handle_tajwid('xan', BA, [KASRAH], 'بِ').endswith('m')
        return self._iqlab_cache

    def get_mad(self, short_vowel: str, next_char: str) -> str | None:
        """Whether short_vowel + next_char form a long vowel.
        Returns the long vowel or None.
        """
        return self.MAD.get((short_vowel, next_char))

    def get_diftong(self, next_char: str) -> str | None:
        """Whether fatḥah + next_char form a diphthong.
        Returns the diphthong or None.
        """
        if next_char == WAW:  return self.DIFTONG_WAW
        if next_char == YA:   return self.DIFTONG_YA
        return None

    # --- Per-system hooks for _trans_word (default: do nothing) ---
    # AA/OO uses these hooks, so changes in _trans_word reach every system.

    def _tafkhim(self, char: str, harakat: list, result: str) -> bool:
        """Whether the fatḥah on this letter is written heavy (AA/OO: O). result = the output so far."""
        return False

    def _vowel_out(self, vowel: str, tafk: bool) -> str:
        """Final form of a vowel in the output, after long vowels, diphthongs, and pause (AA/OO: a→o, aa→oo, …)."""
        return vowel

    def hamzah_latin(self, voiced: bool) -> str:
        """Hamzah sign inside or at the end of a word; voiced = the hamzah is followed by a written vowel."""
        return self.CONSONANTS.get(HAMZA, '’')

    def sep_before(self, result: str, consonant: str) -> str | None:
        """Separator before a consonant; None = use the system's default hyphen rules."""
        return None

    # Output endings after which an unvowelled ي / و is still read (not a lengthening letter)
    MAD_CARRIER_EXTRA = {}

    @staticmethod
    def _is_maushul(raw: str) -> bool:
        """الَّذِي, الَّتِي, الَّذِينَ, اللَّاتِي, اللَّائِي — the letter after the lām with shaddah is ذ/ت/ا/ئ."""
        b = strip_harakat(raw).replace(ALIF_WASHAL, ALIF)
        return len(b) >= 3 and b[:2] == 'ال' and b[2] in ('ذ', 'ت', ALIF, YA_HAMZA, 'ل') and (
            b[2] != 'ل' or (len(b) > 3 and b[3] in (ALIF, 'ذ', 'ت', YA_HAMZA)))

    @staticmethod
    def _muanaqah(line: str) -> str:
        """ۛ … ۛ: the first sign of each pair is removed and the second becomes the pause sign ۚ."""
        k = [0]
        def rep(m):
            k[0] += 1
            return '' if k[0] % 2 else '\u06DA'
        return re.sub('\u06DB', rep, line)

    # Idghām mutajānisain/mutaqāribain: (unvowelled letter, next letter). ل+ر only for قُلْ/بَلْ (across words).
    IDGHAM_PAIRS = frozenset({('د', 'ت'), ('ت', 'د'), ('ت', 'ط'), ('ط', 'ت'), ('ث', 'ذ'),
                              ('ذ', 'ظ'), ('ب', 'م'), ('ق', 'ك')})

    def _apply_idgham_in_word(self, toks: list) -> None:
        """Inside a word: an unvowelled letter (sukun or unmarked in Uthmani spelling) merges into the next.
        If the next letter has a shaddah (Uthmani أَرَدتُّمۡ) the first is dropped; without shaddah (أَرَدْتُمْ,
        بَسَطتَ) the first is written like the second.
        """
        for j in range(1, len(toks) - 1):
            t, nx = toks[j], toks[j + 1]
            if (t['char'], nx['char']) not in self.IDGHAM_PAIRS or t['tasydid'] or t.get('consumed'):
                continue
            if t['harakat'] not in ([], [SUKUN], [SUKUN_UTH]) or not nx['harakat']:
                continue
            if nx['tasydid']:
                t['consumed'] = True
            else:
                t['char'] = nx['char']

    def _drop_idgham_tasydid(self, toks: list) -> None:
        """System without idghām mutajānisain: a shaddah that only marks idghām in Uthmani spelling (عَبَدتُّمۡ,
        بَسَطتَّ, نَخۡلُقكُّم) is ignored: ‘abadtum, not «‘abadttum».
        """
        for j in range(1, len(toks) - 1):
            t, nx = toks[j], toks[j + 1]
            if (t['char'], nx['char']) not in self.IDGHAM_PAIRS or t['tasydid'] or t.get('consumed'):
                continue
            if t['harakat'] in ([], [SUKUN], [SUKUN_UTH]) and nx['tasydid'] and nx['harakat']:
                nx['tasydid'] = False

    def _idgham_cross(self, latin: str, next_char: str) -> str | None:
        """Across words: the final unvowelled letter + the first letter of the next word form a pair."""
        for a, b in self.IDGHAM_PAIRS | {('ل', 'ر')}:
            if b != next_char:
                continue
            ca = self.get_cons(a)
            if a == 'ل' and not latin.lower().endswith(('qul', 'bal')):
                continue
            if ca and latin.endswith(ca):
                return latin[:-len(ca)] + self.get_cons(b)
        return None

    @staticmethod
    def _washal_kasrah_exception(toks) -> bool:
        """Hamzat al-waṣl keeps kasrah although the third letter has ḍammah; closed list (second and third
        letters):
        - imperatives whose ḍammah comes from the plural wāw: امْشُوا imsyū, اقْضُوا iqḍū, ابْنُوا ibnū,
          ائْتُوا i’tū, امْضُوا imḍū;
        - nouns with hamzat al-waṣl (ḍammah is the case ending): ابْنُ ibnu, اسْمُ ismu, امْرُؤٌ imru’un,
          اثْنَا.
        """
        if len(toks) < 3:
            return False
        pair = toks[1]['char'] + toks[2]['char']
        return pair in ('مش', 'قض', 'بن', 'ءت', 'ئت', 'مض', 'سم', 'مر', 'ثن')

    def format_alif_lam(self, is_syamsiyah: bool, syam_lat: str) -> str:
        """Form of the article al-.

        Without hyphen (BaAlwi/English):
            moon letters → 'al'
            sun letters  → 'a'  (the consonant is written by the following shaddah)

        With hyphen (LPMQ/Nahdliyyin):
            moon letters → 'al-'
            sun letters  → 'a' + consonant + '-'  (the shaddah is no longer needed)
        """
        if is_syamsiyah and self.SYAMSIYAH_ASSIMILATION:
            if self.ALIF_LAM_HYPHEN:
                return 'a' + syam_lat + '-'
            else:
                return 'a'   # the shaddah writes the double consonant
        # moon letter, or a system without assimilation (ALA-LC Rule 17c: al-shams)
        return 'al-' if self.ALIF_LAM_HYPHEN else 'al'

    def format_partikel_al(self, partikel: str, cal: str, is_syamsiyah: bool) -> str:
        """Particle + article (wa+al, fi+al, min+al, etc.).
        partikel: 'wa', 'fa', 'fī', 'bi', 'li', 'min', "'an", etc.
        cal: the first letter after the lām
        """
        # fī → fi when joined (shortened before al)
        base = 'fi' if partikel in ('fī', 'fî') else partikel
        if self.PARTICLE_MAD_GUGUR:
            base = self.handle_mad_gugur(base, ALIF_WASHAL)
        an = self.ain_an()
        syam_lat = self.get_cons(cal) if cal else ''
        sep = '-' if self.ALIF_LAM_HYPHEN else ''

        if is_syamsiyah and self.SYAMSIYAH_ASSIMILATION:
            if self._ends_vowel(base):
                return base + syam_lat + sep
            # particle ending in a consonant → add a linking vowel
            penghubung = 'i' if base == an else 'a'
            return base + penghubung + syam_lat + sep
        else:
            if self._ends_vowel(base):
                return base + 'l' + sep
            penghubung = 'i' if base == an else 'a'
            return base + penghubung + 'l' + sep

    @staticmethod
    def _is_proper_name(word: str) -> bool:
        """Whether an Arabic word (with or without a particle or article) is a name in PROPER_NAMES."""
        raw = word
        for pfx in (_SKIP1, _SKIP):
            if raw.startswith(pfx):
                raw = raw[len(pfx):]
                break
        # Skeleton with shaddah (for keys with shaddah) and without any mark
        bare = ''.join(c for c in raw if (not is_harakat(c) or c == TASYDID) and c != TATWEEL)
        vocalized = any(is_harakat(c) for c in raw)
        for a in (ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW, ALIF_WASHAL, ALIF_MAD):
            bare = bare.replace(a, ALIF)
        bare = bare.replace(ALIF_MAQSU, YA)
        # An attached particle (لِمُحَمَّدٍ → limuḥammad) is NOT removed: no capitals inside a Latin word.
        # Particles separated earlier are segments of their own.
        cands = {bare}
        for c in list(cands):
            if c.startswith(ALIF + LAM) and len(c) > 4:
                cands.add(c[2:])
            if c.startswith(LAM + LAM) and len(c) > 4:
                cands.add(c[2:])
        for c in cands:
            plain = c.replace(TASYDID, '')
            if plain in PROPER_NAMES:
                return True
            shadda_forms = PROPER_NAMES_SHADDA.get(plain)
            # Vocalised word: the shaddah of the key is required; unvocalised word: the skeleton is enough
            if shadda_forms and (c in shadda_forms if vocalized else True):
                return True
        return False

    @staticmethod
    def _implicit_alif(word: str) -> str:
        """Insert a dagger alif (ٰ) in standard words with an unwritten alif (IMPLICIT_ALIF).

        Only if the target letter has fatḥah (or no vowel yet) and no dagger alif or alif follows. Prefixes و ف
        ب ل ك and the article ال are recognised.
        """
        letters = [(k, c) for k, c in enumerate(word) if not is_harakat(c) and c != TATWEEL]
        bare = ''.join(c for _, c in letters)
        norm = bare.replace(ALIF_HAMZA_BELOW, ALIF).replace(ALIF_HAMZA_ABOVE, ALIF).replace(ALIF_WASHAL, ALIF)
        for pre in ('', '\u0648', '\u0641', '\u0628', '\u0644', '\u0643'):
            if not norm.startswith(pre):
                continue
            core = norm[len(pre):]
            if core.startswith('\u0627\u0644') and core[2:] in ('\u0631\u062d\u0645\u0646', '\u0633\u0645\u0648\u0627\u062a', '\u0627\u0644\u0647'):
                pre, core = pre + '\u0627\u0644', core[2:]
            for sfx in IMPLICIT_ALIF_SUFFIX:
                stem = core[:len(core) - len(sfx)] if sfx else core
                if (sfx and not core.endswith(sfx)) or stem not in IMPLICIT_ALIF:
                    continue
                if stem == '\u0627\u0644\u0647':
                    # إِلَه must have its hamzah below in the original; other الله/اله are left alone (or an alif
                    # with kasrah but no hamzah sign: اِلهَ)
                    k0 = letters[len(pre)][0]
                    if bare[len(pre)] != ALIF_HAMZA_BELOW and not (
                            bare[len(pre)] == ALIF and word[k0 + 1:k0 + 2] == KASRAH):
                        continue
                pos = len(pre) + IMPLICIT_ALIF[stem]
                k = letters[pos][0]
                j = k + 1
                marks = ''
                while j < len(word) and (is_harakat(word[j]) or word[j] == TATWEEL):
                    marks += word[j]; j += 1
                if SUPERSCRIPT_ALIF in marks or (j < len(word) and word[j] == ALIF):
                    return word
                if marks and FATHAH not in marks:
                    return word
                return word[:j] + SUPERSCRIPT_ALIF + word[j:]
        return word

    def ain_an(self) -> str:
        """The particle عَنْ with this system's ‘ayn (‘an / ʻan / ʿan …)."""
        return self.CONSONANTS.get('ع', "'") + 'an'

    def format_jalalah(self, word: str) -> tuple[str | None, bool]:
        """Recognise and write the divine name (الله and its variants).
        Returns (latin_string, is_full_form) or (None, False)
        """
        bare = strip_harakat(word).replace(ALIF_WASHAL, ALIF)\
                                  .replace(ALIF_HAMZA_ABOVE, ALIF)\
                                  .replace(ALIF_HAMZA_BELOW, ALIF)

        is_full      = (bare == 'الله')
        is_allahumma = (bare == 'اللهم')
        is_partial   = (bare == 'لله')
        # Oath tā’ / interrogative hamzah + bi: تَٱللَّهِ tallāhi, أَبِٱللَّهِ abillāhi
        qasam = {'تالله': 'ta', 'ابالله': 'abi'}.get(bare)
        if qasam:
            base = qasam + self.JALALAH_PREFIX_SEP + 'll' + self.MAD.get(('a', ALIF), 'ā') + 'h'
            for c in reversed(word):
                if c == KASRAH:  return base + 'i', False
                if c in (FATHAH, DHAMMAH) or (is_arabic(c) and not is_harakat(c)): break
            return base, False

        # Note: لَّهُ on its own (e.g. يَكُن لَّهُۥ, where the shaddah marks idghām) is NOT the divine name; it is
        # read "lahū". The form لَّهِ for the divine name appears only after li/bi has been split and is handled
        # in handle_partikel.
        if not (is_full or is_partial or is_allahumma):
            return None, False

        a_long = self.MAD.get(('a', ALIF), 'ā')

        if is_allahumma:
            return 'all' + a_long + 'humma', True

        if is_full:
            base = 'all' + a_long + 'h'
        else:
            # لله = li + the divine name; DMG Supplement §8 writes li-llāhi. لَلَّهُ (emphatic la) → lallāhu;
            # otherwise li
            _p = 'la' if len(word) > 1 and word[1] == FATHAH else 'li'
            base = _p + self.JALALAH_PREFIX_SEP + 'll' + a_long + 'h'

        for c in reversed(word):
            if c == KASRAH:  return base + 'i', is_full
            if c == FATHAH:  return base + 'a', is_full
            if c == DHAMMAH: return base + 'u', is_full
            if is_arabic(c) and not is_harakat(c): break

        return base, is_full

    def _wsp(self) -> str:
        """Separator before an article elided after a vowel (WASHAL_SPACED: «fī l-ġurfa»)."""
        return ' ' if self.WASHAL_SPACED else ''

    def jalalah_context(self, before: str, jal: str) -> str:
        """The divine name joined to preceding Latin text (before). Default: unchanged.
        Override if the system distinguishes a heavy and light lām by the previous vowel (AA/OO).
        """
        return jal

    def handle_tajwid(self, latin: str, next_char: str,
                      next_harakat: list = None, next_text: str = None) -> str:
        """Apply tajwīd across words to the end of the previous word: iqlāb, idghām with and without ghunnah,
        special ikhfā’.
        Override if the system does not show tajwīd.
        """
        if not self.TAJWID_CROSS or not latin or not next_char:
            return latin

        # Guard: a final long vowel (nā/nâ etc.) is not tanwīn
        for lv in self.LONG_VOWELS:
            if latin.endswith('n' + lv):
                return latin

        # Special ikhfā’ across words (e.g. ng before qāf/kāf in Nahdliyyin)
        if latin.endswith('n'):
            ikh = self.handle_ikhfa(next_char)
            if ikh is not None:
                return latin[:-1] + ikh

        if self.IDGHAM_MUTAJANISAIN:
            idg = self._idgham_cross(latin, next_char)
            if idg is not None:
                return idg

        # Iqlāb: nūn/tanwīn + bā’ → m
        if next_char == BA:
            ba_hidup = next_harakat is None or (next_harakat and next_harakat[0] != SUKUN)
            if ba_hidup:
                for s, r in [('an','am'), ('in','im'), ('un','um')]:
                    if latin.endswith(s): return latin[:-len(s)] + r
                if latin.endswith('n'): return latin[:-1] + 'm'

        # Idghām with ghunnah: nūn/tanwīn + yā’/mīm/wāw/nūn
        ig = {YA: 'y', 'م': 'm', WAW: 'w', NUN: 'n'}
        if next_char in ig:
            m = ig[next_char]
            for s, v in [('an','a'), ('in','i'), ('un','u')]:
                if latin.endswith(s): return latin[:-len(s)] + v + m
            if latin.endswith('n') and len(latin) > 1:
                return latin[:-1] + m

        # Idghām without ghunnah: nūn/tanwīn + lām/rā’
        if next_char in (LAM, 'ر'):
            m = 'l' if next_char == LAM else 'r'
            for s, v in [('an','a'), ('in','i'), ('un','u')]:
                if latin.endswith(s): return latin[:-len(s)] + v + m
            if latin.endswith('n') and len(latin) > 1:
                return latin[:-1] + m

        return latin

    def handle_ikhfa(self, next_char: str) -> str | None:
        """Special ikhfā’: unvowelled nūn before certain letters.
        Returns the replacement for 'n', or None (default) if there is none.
        Overridden in Nahdliyyin for ng before qāf/kāf.
        """
        return None

    def handle_mad_gugur(self, latin: str, next_word_raw: str) -> str:
        """A long vowel at the end of a word is shortened before hamzat al-waṣl.
        Override if the system does not do this.
        """
        if not self.MAD_GUGUR or not latin or not self._next_is_alwashal(next_word_raw):
            return latin
        MAD_SHORT = {'ā':'a','ī':'i','ū':'u','â':'a','î':'i','û':'u'}
        if latin[-1] in MAD_SHORT:
            return latin[:-1] + MAD_SHORT[latin[-1]]
        return latin

    def handle_mad_shilah(self, latin: str, next_word_raw: str) -> str:
        """Mad ṣilah: the pronoun hā’ is lengthened if a vowelled word follows (switch MAD_SHILAH)."""
        if not self.MAD_SHILAH:
            return latin
        if not next_word_raw or self._next_is_alwashal(next_word_raw):
            return latin   # خَلَقَهُ اللَّهُ → khalaqahullāh (not khalaqahūllāh)
        VOWELS = set('aiuāīūâîû')
        i_long = self.MAD.get(('i', YA), 'ī')
        u_long = self.MAD.get(('u', WAW), 'ū')

        # The pronoun hā’ is lengthened only if the previous letter has a short vowel (bihī, lahū), not after an
        # unvowelled letter, a long vowel, or a diphthong: fīhi, ‘alaihi, iḍribūhu, minhu.
        SHORT = set('aiu')
        dift = {d for d in (self.DIFTONG_YA, self.DIFTONG_WAW) if d and d[-1] in VOWELS}
        def short_before(x):
            return len(x) >= 3 and x[-3] in SHORT and x[-4:-2] not in dift
        if latin.endswith('hi') and short_before(latin):
            return latin[:-2] + 'h' + i_long
        if latin.endswith('hu') and short_before(latin):
            return latin[:-2] + 'h' + u_long
        return latin

    def post_process(self, result: str, unit_text: str,
                     is_final: bool, has_punct: bool) -> str:
        """Post-processing after a unit has been transliterated.
        Override for special normalisation.
        """
        return result

    def format_muqattha(self, char: str) -> str:
        """Names of the muqaṭṭa‘āt letters.
        Override if the names are spelled differently.
        """
        DEFAULT = {
            ALIF:'Alif', 'ب':'Bā', 'ت':'Tā', 'ث':'Tsā', 'ج':'Jīm',
            'ح':'Ḥā', 'خ':'Khā', 'د':'Dāl', 'ذ':'Dzāl', 'ر':'Rā',
            'ز':'Zāy', 'س':'Sīn', 'ش':'Syīn', 'ص':'Shād', 'ض':'Dhād',
            'ط':'Thā', 'ظ':'Zhā', 'ع':'\u2018Ain', 'غ':'Ghain', 'ف':'Fā',
            'ق':'Qāf', 'ك':'Kāf', 'ل':'Lām', 'م':'Mīm', 'ن':'Nūn',
            'و':'Wāw', 'ه':'Hā', 'ء':'Hamzah', 'ي':'Yā',
        }
        return DEFAULT.get(char, char)


    def _process_line(self, line: str) -> str:
        """Process one line of text."""
        result = self._process_with_brackets(line)
        if _NAME in result:
            # Proper names: the first letter of the LATIN WORD that contains the name is capitalised
            result = re.sub(r'[^\s]*' + _NAME + r'[^\s]*',
                            lambda m: self._capitalize_start(m.group(0).replace(_NAME, '')), result)
        result = re.sub(r'-{2,}', '-', result)
        result = re.sub(r'  +', ' ', result)
        result = result.strip()
        if result and self.CAPITALIZE_FIRST:
            result = self._capitalize_start(result)
            # Capital after a full stop (end of verse)
            result = re.sub(
                r'\.(\s+)(\S+)',
                lambda m: '.' + m.group(1) + self._capitalize_start(m.group(2)),
                result
            )
        return result

    # Apostrophe, ‘ayn, and hamzah signs that are not letters are skipped when capitalising
    _APOS_CHARS = "'‘’ʻʼʿʾ([«\"“"   # also opening brackets and quotes: «(Allāhumma)»

    def _capitalize_start(self, s: str) -> str:
        """Capitalise the start of a string, with two exceptions:
        1. The article al-/aC- stays lower case if CAPITALIZE_ARTICLE=False (ALA-LC Rule 18a); the capital goes
        to the word after it.
        2. An initial apostrophe or ‘ayn is skipped: 'alaa -> 'Alaa.
        """
        if not s:
            return s
        if not self.CAPITALIZE_ARTICLE:
            # System without assimilation: the article is always «al-» (أَدْهَمُ is not «ad-Ham»)
            m = re.match(r"a[a-zšṣṭẓḍġḫṯḏž]?-" if self.SYAMSIYAH_ASSIMILATION else r"al-", s)
            if m:
                rest = s[m.end():]
                return s[:m.end()] + self._capitalize_start(rest)
        i = 0
        while i < len(s) and s[i] in self._APOS_CHARS:
            i += 1
        if i < len(s):
            return s[:i] + s[i].upper() + s[i+1:]
        return s

    def _process_with_brackets(self, line: str) -> str:
        """Handle square brackets [...], round brackets (...), and the marker {Q...}."""
        # Qur'anic pause sign → Latin punctuation
        for sign, repl in WAQAF_SIGNS.items():
            line = line.replace(sign, '' if sign == '\u06D6' and self.WAQF_SALI_LANJUT else repl)
        # Arabic digits are a verse number or an ordinary number, decided by how the line is written:
        # - Qur'anic text (ornaments ﴾﴿۝ or typical Uthmani signs: ٱ, ٓ, ٖ, ٗ, ٞ, U+06D6–06ED, U+08F0–08F2), OR a
        #   line that ends with a free-standing number → verse number → full stop between verses;
        # - otherwise an ordinary number → Latin digits (٣ → 3, ١١٣٢هـ → 1132 h).
        # Known limit: «سُورَةُ الْبَقَرَةِ ٢٥٥» cannot be told apart from a numbered verse without ornaments
        # (رَبِّ مُوسَىٰ وَهَٰرُونَ ١٢٢), so it also becomes a full stop; use Latin digits (255) to keep the
        # number.
        if (re.search(r'[\ufd3e\ufd3f\u06dd\u0671\u0653\u0656\u0657\u065e\u06d6-\u06ed\u08f0-\u08f2]', line)
                or re.search(r'(^|\s)[\u0660-\u0669]+\s*$', line)):
            line = re.sub(r'[\u0660-\u0669]+', '.', line)
        else:
            line = line.translate(ARABIC_DIGITS)
        line = line.replace('\u066A', '%')                      # ٪ Arabic percent sign
        # Digits attached to an Arabic letter are separated so that they are not lost (١١٣٢هـ → 1132 h)
        line = re.sub(r'(?<=[\u0600-\u06FF])(?=\d)|(?<=\d)(?=[\u0600-\u06FF])', ' ', line)
        # Verse ornaments
        line = line.replace('﴿', '').replace('﴾', '')
        # «*» between rhymed phrases → comma: a pause, not a symbol
        line = re.sub(r'\s*\*\s*(?=\S)', '، ', line)
        # The sign / between Arabic words
        line = re.sub(r'(?<=[\u0600-\u06FF])\s*/\s*(?=[\u0600-\u06FF])', ' / ', line)

        parts = re.split(r'(\{Q[t]? [^}]*\}|\{Q_REF [^}]*\}|\[[^\]]*\]|\([^\)]*\))', line)
        # Only the last part with Arabic letters is read in pause at the end of the line. Brackets inside a
        # sentence do not interrupt it: (اللَّهُمَّ) إِنَّكَ → (Allāhumma) innaka.
        last = max((k for k, p in enumerate(parts) if any(is_arabic(c) for c in p)), default=-1)
        out = []
        for k, p in enumerate(parts):
            final = k >= last
            if re.match(r'^\{Qt ', p) and p.endswith('}'):
                out.append(self._transliterate_inner(p[4:-1], final))
            elif re.match(r'^\{Q', p) and p.endswith('}'):
                pass  # verse references are not shown
            elif p.startswith('[') and p.endswith(']'):
                out.append('[' + self._transliterate_inner(p[1:-1], final) + ']')
            elif p.startswith('(') and p.endswith(')'):
                out.append('(' + self._transliterate_inner(p[1:-1], final) + ')')
            else:
                # the space next to a bracket is kept: «walad (QS …)»
                lead = p[:len(p) - len(p.lstrip())] if k > 0 else ''
                trail = p[len(p.rstrip()):] if k < len(parts) - 1 else ''
                res = self._transliterate_inner(p.strip(), final)
                if res[:1] in ('.', ',', ';', ':', '!', '?'):
                    lead = ''                      # «… (QS 2:233).», not «… (QS 2:233) .»
                out.append(lead + res + trail)
        return ''.join(out)

    def _transliterate_inner(self, text: str, line_final: bool = True) -> str:
        """Transliterate Arabic text unit by unit (separated by punctuation).
        line_final=False: a part in the middle of a line, whose last unit is in pause only if its own
        punctuation follows.
        """
        if not text:
            return ''
        PUNCT = r'(?:[،!?;\u060c\u061b\u061f\u08DD]|(?<!\d)[.,:]|[.,:](?!\d))'
        parts = re.split(r'(' + PUNCT + r')', text)
        units = []
        i = 0
        while i < len(parts):
            unit  = parts[i]
            punct = parts[i+1] if i+1 < len(parts) else ''
            units.append((unit, punct))
            i += 2
        if not units:
            units = [(text, '')]

        WAQAF_PUNCT = {'.','。',',','،',';','؛',':','!','?','؟', SAKTAH}
        out = []
        total = len(units)
        for idx, (unit, punct) in enumerate(units):
            is_final = (idx == total - 1) and line_final
            has_punct = punct in WAQAF_PUNCT
            if self.LPMQ_WAQF_BRACKET and (is_final or has_punct):
                unit_result = self._waqf_bracket_unit(unit, is_final, has_punct)
            else:
                unit_result = self._transliterate_unit(unit, is_final, has_punct)
            unit_result = self.post_process(unit_result, unit, is_final, has_punct)
            if out and out[-1] == self.SAKTAH_SEP:
                unit_result = unit_result.lstrip()          # «man…rāq» (with a space as SAKTAH_SEP: one space)
            out.append(unit_result.rstrip())
            # Arabic punctuation → Latin
            PUNCT_MAP = {'،': ',', '؛': ';', '؟': '?'}
            p = punct
            for a, l in PUNCT_MAP.items():
                p = p.replace(a, l)
            if p == SAKTAH:
                out.append(self.SAKTAH_SEP)
                continue
            out.append(p)
            if p and not is_final:
                out.append(' ')
        return ''.join(out)

    def _transliterate_unit(self, unit_text: str, is_final=False, has_punct=False) -> str:
        """Transliterate one unit (between punctuation marks)."""
        segs = presplit_text(unit_text, self.PARTICLE_SPLIT, self.PARTICLE_FUSED)
        return self._process_segments(segs, is_final, has_punct)


    def _waqf_bracket_unit(self, unit_text: str, is_final: bool, has_punct: bool) -> str:
        """LPMQ_WAQF_BRACKET: the final vowel dropped in pause is written in brackets — raḥīm(i), kaṡīrā(n)."""
        res, washol = self._process_segments(presplit_text(unit_text, self.PARTICLE_SPLIT, self.PARTICLE_FUSED),
                                             is_final, has_punct, want_washal=True)
        if washol is None:
            washol = self._transliterate_unit(unit_text, False, False)
        return self._apply_waqf_bracket(res, washol)

    def _apply_waqf_bracket(self, waqf: str, washol: str) -> str:
        if not waqf or not washol:
            return waqf
        waqf_core   = waqf.rstrip()
        washol_core = washol.rstrip()
        trailing    = waqf[len(waqf_core):]
        if not waqf_core or not washol_core:
            return waqf
        min_len = min(len(waqf_core), len(washol_core))
        common = 0
        for k in range(min_len):
            if waqf_core[k] == washol_core[k]: common += 1
            else: break
        tail_washol = washol_core[common:]
        if not tail_washol:
            return waqf
        # Tanwīn with small mīm (Qur'anic iqlāb, مَّسَدِۭ masadim) is written by Kemenag as tanwīn: masad(in)
        if tail_washol in ('am', 'im', 'um'):
            tail_washol = tail_washol[0] + 'n'
        VALID = {'a','i','u','an','in','un','ta','ti','tu','tan','tin','tun','ā','ī','ū'}
        if tail_washol not in VALID:
            return waqf
        # Tanwīn fatḥ: ā in pause, only the dropped nūn goes in brackets — kaṡīrā(n)
        if tail_washol == 'an' and waqf_core.endswith('ā'):
            return waqf_core + '(n)' + trailing
        return waqf_core + '(' + tail_washol + ')' + trailing

    def _get_lam_tasydid_vowel(self, raw_word: str) -> str:
        """If the word begins with الَّ (lām with shaddah), return the vowel of the lām (usually 'a'), otherwise
        ''.
        Used for alladzīna, walladzīna, etc.
        """
        from arabic_transliterator.engine import tokenize
        toks = tokenize(raw_word)
        si = 0
        if toks and toks[0]['char'] in (ALIF, ALIF_WASHAL, '\u0671'):
            si = 1
        if si < len(toks) and toks[si]['char'] == LAM:
            lam_t = toks[si]
            if lam_t['tasydid']:
                v = self.get_vowel_short(lam_t['harakat'])
                if v and v not in ('SILENT', 'SILENT_SUKUN', None, ''):
                    return v
        return ''

    def _process_segments(self, segs: list, is_final=False, has_punct=False, want_washal=False):
        """Process all segments produced by presplit."""
        apply_waqaf = has_punct or is_final
        out = []
        muanaqah_count = 0
        # want_washal (LPMQ pause brackets): the connected form of the last word, computed in place because only
        # that word differs between pause and connected reading. None = path not tracked.
        washal_last = None
        prev = ''
        i = 0
        n = len(segs)

        def next_arab(fi):
            j = fi + 1
            while j < n and segs[j][1] in ('space', 'other'):
                j += 1
            return j if j < n else -1

        def is_last_arab(fi):
            # LETTERS only: a stray sign at the end of a verse (ۛ, ۩) is not a word — «yasjudūn ۩» is still in
            # pause
            for j in range(fi + 1, n):
                t, tg = segs[j]
                if tg not in ('space', 'other') and any(is_arabic(c) and c.isalpha() for c in t):
                    return False
            return True

        def has_sp(a, b):
            return any(segs[j][1] == 'space' and segs[j][0] for j in range(a+1, b))

        def rm_sp(a, b):
            for j in range(a+1, b):
                if segs[j][1] == 'space':
                    segs[j] = ('', 'space')

        def emit(s):
            nonlocal prev
            out.append(s)
            if s.strip():
                prev = s

        def attach_next_article(trans: str, idx: int, ni: int, waqaf_word: bool) -> str:
            """Write the article of the next word, whose hamzat al-waṣl is dropped, at the end of this word
            (fil-ardli, yaumid-dīn, nārallatī).
            """
            if ni < 0 or waqaf_word or not self.SYAMSIYAH_ASSIMILATION:
                return trans
            raw_ni = segs[ni][0]
            for ps in (_SKIP1, _SKIP):
                if raw_ni.startswith(ps):
                    raw_ni = raw_ni[len(ps):]; break
            if self.format_jalalah(raw_ni)[0] or not self._is_al_start(raw_ni):
                return trans
            cal = self._char_after_lam(raw_ni)
            if not cal or not self._ends_vowel(trans):
                return trans
            bare = segs[ni][0].lstrip(_SKIP1).lstrip(_SKIP)
            if cal not in SYAMSIYAH:
                trans += self._wsp() + ('l-' if self.ALIF_LAM_HYPHEN else 'l')
                segs[ni] = (_SKIP + bare, segs[ni][1])
                if self.ALIF_LAM_HYPHEN: rm_sp(idx, ni)
                return trans
            sl = self.get_cons(cal)
            if not sl:
                return trans
            ltv = self._get_lam_tasydid_vowel(raw_ni) if cal == LAM else ''
            if ltv and self.AMBIG_SEP:
                # BaAlwi/English: only a final lām, the space stays; lām + vowel is written in the SKIP1 path
                # ('la-dzīna')
                trans += sl
            elif ltv:
                # Assimilated lām with shaddah (الَّذِيْنَ) → 'll' + vowel; DMG Supplement §7: the article always
                # takes a hyphen «rabbi l-layli», «ṣirāṭa l-laḏīna»; relative pronouns without a hyphen
                # (Nahdliyyin)
                hy = ((self.ALLADZI_HYPHEN and not (self.MAUSHUL_NO_HYPHEN and self._is_maushul(raw_ni)))
                      or self.WASHAL_SPACED)
                trans += self._wsp() + sl + ('-' if hy else '') + sl + ltv
                rm_sp(idx, ni)
            else:
                trans += self._wsp() + sl + ('-' if self.ALIF_LAM_HYPHEN else '')
                if self.ALIF_LAM_HYPHEN: rm_sp(idx, ni)
            segs[ni] = (_SKIP1 + bare, segs[ni][1])
            return trans

        # ------------------------------------------------------------------
        # Particle (wa, fa, fī, bi, li) + next word
        # ------------------------------------------------------------------
        def handle_partikel(p_lat: str, mode: str, idx: int):
            nonlocal i, prev

            ni = next_arab(idx)
            if ni < 0:
                emit(p_lat)
                if mode == 'pisah' and not has_sp(idx, n):
                    out.append(' ')
                i = idx + 1
                return

            ns_text = segs[ni][0]
            raw_ns = ns_text
            for pfx in (_SKIP1, _SKIP):
                if raw_ns.startswith(pfx):
                    raw_ns = raw_ns[len(pfx):]
                    break

            # --- Divine name ---
            jal, is_full = self.format_jalalah(raw_ns)
            bare_ns = strip_harakat(raw_ns).replace(ALIF_WASHAL, ALIF)\
                                           .replace(ALIF_HAMZA_ABOVE, ALIF)
            is_jal = bare_ns == 'الله' or strip_harakat(raw_ns) in ('له', 'لله')

            # Fallback: لَّهِ after li/bi
            if not jal and strip_harakat(raw_ns) == 'له' and p_lat in ('li', 'bi'):
                a_long = self.MAD.get(('a', ALIF), 'ā')
                for c in reversed(raw_ns):
                    if c == KASRAH:  jal = 'll' + a_long + 'hi'; break
                    if c == FATHAH:  jal = 'll' + a_long + 'ha'; break
                    if c == DHAMMAH: jal = 'll' + a_long + 'hu'; break
                    if is_arabic(c) and not is_harakat(c): break
                if not jal:
                    jal = 'll' + a_long + 'h'
                is_jal = True

            if is_jal and jal:
                # wa/fa + lillāhi → do not merge
                if p_lat in ('wa', 'fa') and not is_full and jal.startswith('li'):
                    pass
                # ALA-LC Rule 23: only bi/li merge (billāh, lillāh); wa/fa → wa-Allāh
                elif (p_lat in ('wa', 'fa') and is_full and not self.JALALAH_MERGE_WORD
                      and not self.JALALAH_PREFIX_SEP):
                    emit(p_lat + self.PREFIX_SEP)      # wa- + Allāh (the divine name is processed on its own)
                    rm_sp(idx, ni)
                    i = idx + 1
                    return
                # Separate particles (yā, fī, ‘alā, min, ‘an) do not merge in the academic systems: ALA-LC Rule 19
                # «ʻalá al-ʻayn», IJMES «fī al-ʿIrāq» → yā Allāh; DMG Supplement §2 «fī l-ġurfa» → yā llāhu, mina
                # llāhi. The divine name is processed on its own.
                elif (p_lat not in self.INSEPARABLE_PARTICLES
                      and (not self.JALALAH_MERGE_WORD or self.WASHAL_SPACED
                           or (self.YA_JALALAH_SPLIT and p_lat == 'y' + self.MAD.get(('a', ALIF), 'ā')))):
                    p_out = p_lat
                    if self.WASHAL_SPACED and not self._ends_vowel(p_lat):
                        p_out += 'i' if p_lat == self.ain_an() else 'a'
                    emit(p_out)
                    if not has_sp(idx, ni):
                        out.append(' ')
                    if self.YA_JALALAH_SPLIT:
                        prev = _NAME            # marker: the following divine name stays whole and capitalised (yā Allāhu)
                    i = idx + 1
                    return
                else:
                    jal_sfx = jal[1:] if jal.startswith('a') else jal
                    _jsep = (self.JALALAH_PREFIX_SEP
                             if p_lat in self.INSEPARABLE_PARTICLES else '')
                    # Particle ending in a consonant (min, ‘an) + the divine name: linking vowel, as before the
                    # article
                    if not self._ends_vowel(p_lat) and jal_sfx.startswith('ll'):
                        jal_sfx = ('i' if p_lat == self.ain_an() else 'a') + jal_sfx
                    if self.PARTICLE_MAD_GUGUR and jal_sfx.startswith('ll'):
                        p_lat = self.handle_mad_gugur(p_lat, ALIF_WASHAL)   # ‘alallāh
                    # the vowel right before the lām of the divine name (including the linking vowel: minallāh,
                    # ‘anillāh)
                    _k = jal_sfx.find('ll')
                    jal_sfx = self.jalalah_context(p_lat + (jal_sfx[:_k] if _k > 0 else ''), jal_sfx)
                    merged = p_lat + _jsep + jal_sfx
                    rm_sp(idx, ni)
                    segs[ni] = ('', 'other')
                    emit(merged)
                    i = idx + 1
                    return

            # --- bi: joined only to a pronoun or bismi ---
            if p_lat == 'bi':
                bare_next = strip_harakat(raw_ns).replace(ALIF_WASHAL, ALIF)\
                                                 .replace(ALIF_HAMZA_ABOVE, ALIF)
                is_bismi  = bare_next.startswith('اسم') or bare_next.startswith('سم')
                sn = strip_harakat(raw_ns)
                is_dhamir = bare_next in DHAMIR_SUFFIX or (0 < len(sn) <= 3 and sn[0] in {'ه','ك'})
                if not is_bismi and not is_dhamir:
                    mode = 'pisah'

            # --- li: joined only to a pronoun ---
            if p_lat == 'li':
                bare_next = strip_harakat(raw_ns).replace(ALIF_WASHAL, ALIF)\
                                                 .replace(ALIF_HAMZA_ABOVE, ALIF)
                sn = strip_harakat(raw_ns)
                is_dhamir = bare_next in DHAMIR_SUFFIX or (0 < len(sn) <= 3 and sn[0] in {'ه','ك'})
                if not is_dhamir:
                    mode = 'pisah'

            # --- bi/li + word with hamzah: joined, hamzah written (bi'âyâtî) ---
            if (self.PARTICLE_HAMZA_JOIN and p_lat in ('bi', 'li') and raw_ns
                    and raw_ns[0] in (ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW, ALIF_MAD, HAMZA)):
                p_lat = p_lat + self.CONSONANTS.get(HAMZA, "'")
                mode = 'sambung'

            # --- al- + word ---
            raw_for_al = raw_ns
            if raw_ns and raw_ns[0] == LAM and len(raw_ns) > 1 and raw_ns[1] == SUKUN:
                raw_for_al = ALIF + raw_ns
            if self._is_al_start(raw_for_al):
                cal   = self._char_after_lam(raw_for_al)
                is_sy = cal in SYAMSIYAH if cal else False
                pfx   = self.format_partikel_al(p_lat, cal, is_sy)
                # Special case: assimilated lām with shaddah (الَّذِيْنَ). The prefix takes the vowel of the lām
                # ('la') so that SKIP1 does not insert the lām again
                _lam_tasydid_vowel = ''
                if cal == LAM and is_sy:
                    # Check whether the lām in raw_ns has a shaddah
                    _toks_check = tokenize(raw_ns)
                    _si = 0
                    if _toks_check and _toks_check[0]['char'] in (ALIF, ALIF_WASHAL, '\u0671'):
                        _si = 1
                    if _si < len(_toks_check) and _toks_check[_si]['char'] == LAM:
                        _lam_t = _toks_check[_si]
                        if _lam_t['tasydid']:
                            _v = self.get_vowel_short(_lam_t['harakat'])
                            if _v and _v not in ('SILENT', 'SILENT_SUKUN', None):
                                _lam_tasydid_vowel = _v
                if _lam_tasydid_vowel and not self.AMBIG_SEP:
                    # Lām with shaddah (الَّ): double the lām in the prefix and add its vowel, e.g. 'wal' →
                    # 'walla', 'wal-' → 'wal-la', 'fil-' → 'fil-la'.
                    # Only for systems without AMBIG_SEP; with AMBIG_SEP (BaAlwi/English) the prefix is unchanged
                    # and lām + vowel are handled in SKIP1 as part of 'la-dzīna'.
                    if pfx.endswith('-') and self.MAUSHUL_NO_HYPHEN and self._is_maushul(raw_ns):
                        pfx = pfx[:-1] + 'l' + _lam_tasydid_vowel          # walladzîna
                    elif pfx.endswith('-'):
                        pfx = pfx + 'l' + _lam_tasydid_vowel
                    elif pfx.endswith('l'):
                        pfx = pfx + 'l' + _lam_tasydid_vowel
                    else:
                        pfx = pfx + _lam_tasydid_vowel
                out.append(pfx)
                segs[ni] = ((_SKIP1 if is_sy else _SKIP) + raw_ns, segs[ni][1])
                _pfx_ends_vowel = pfx and pfx[-1] in ('a','i','u','ā','ī','ū','â','î','û')
                if _lam_tasydid_vowel and self.AMBIG_SEP:
                    # AMBIG_SEP + lām with shaddah: keep the space, so 'wal' + ' ' + 'la-dzīna' (not 'walladzīna')
                    if mode == 'pisah' and not pfx.endswith('-') and not _pfx_ends_vowel:
                        out.append(' ')
                else:
                    rm_sp(idx, ni)
                    if mode == 'pisah' and not pfx.endswith('-') and not _pfx_ends_vowel:
                        out.append(' ')
                prev = pfx
                i = idx + 1
                return

            # --- ordinary word: apply tajwīd to the particle ---
            tc, tc_har = self._get_tajwid_target(ns_text)
            trans_p = self.handle_tajwid(p_lat, tc, tc_har, ns_text) if tc else p_lat
            # The long vowel of the particle is dropped before hamzat al-waṣl (عَلَى ٱلنَّبِيِّ ‘alan-nabiyy)
            if self.PARTICLE_MAD_GUGUR and mode == 'pisah':
                trans_p = self.handle_mad_gugur(trans_p, raw_ns)
            out.append(trans_p)
            # Academic style: inseparable particles are joined with '-'
            _psep = (self.PREFIX_SEP
                     if self.PREFIX_SEP and p_lat in self.INSEPARABLE_PARTICLES
                     else '')
            # a whole ibn (IBN_SEPARATE) keeps its alif: «yā ibn», «fī ibn»
            _ibn_utuh = self.IBN_SEPARATE and strip_harakat(raw_ns).replace(ALIF_WASHAL, ALIF) in ('ابن', 'بن')
            if (mode == 'pisah' and self._next_is_alwashal(raw_ns) and self._ends_vowel(trans_p)
                    and not _ibn_utuh):
                rm_sp(idx, ni)
                if _psep: out.append(_psep)
            elif mode == 'pisah':
                if _psep:
                    rm_sp(idx, ni)
                    out.append(_psep)
                elif not has_sp(idx, ni):
                    if not out or out[-1] != ' ':
                        out.append(' ')
            else:
                rm_sp(idx, ni)
                if _psep: out.append(_psep)
            prev = trans_p
            i = idx + 1

        # ------------------------------------------------------------------
        # Table of attached particles
        # ------------------------------------------------------------------
        FI_LONG = 'f' + self.MAD.get(('i', YA), 'ī')
        PTAG = {
            'partikel_wa':  ('wa',      'pisah'),
            'partikel_fa':  ('fa',      'pisah'),
            'partikel_fī':  (FI_LONG,   'pisah'),
            'partikel_bi':  ('bi',      'sambung'),
            'partikel_li':  ('li',      'pisah'),
            'partikel_la':  ('la',      'pisah'),
            'partikel_lil': ('lil',     'pisah'),
            'partikel_ka':  ('ka',      'pisah'),
        }

        # Table of separate particles
        A_LONG = self.MAD.get(('a', ALIF), 'ā')
        AIN_AN = self.ain_an()
        PARTIKEL_STANDALONE = {
            'وَ':   ('wa',           'pisah'),
            'فَ':   ('fa',           'pisah'),
            'فِي':  (FI_LONG,        'pisah'),
            'فِيْ': (FI_LONG,        'pisah'),
            'مِنَ': ('min',          'pisah'),
            'مِنْ': ('min',          'pisah'),
            'مِن':  ('min',          'pisah'),
            'مَنْ': ('man',          'pisah'),
            'مَن':  ('man',          'pisah'),
            'عَنِ': (AIN_AN,          'pisah'),
            'عَنْ': (AIN_AN,          'pisah'),
            'عَن':  (AIN_AN,          'pisah'),
            'عَلَى':(AIN_AN[:-1] + 'l' + self.MAD.get(('a', ALIF_MAQSU), A_LONG), 'pisah'),   # ALA-LC ʻalá
            'يَا':  ('y' + A_LONG,   'pisah'),
            'بِ':   ('bi',           'pisah'),
            'لِ':   ('li',           'sambung'),
            'لَ':   ('la',           'sambung'),
            'لِلْ': ('lil',          'pisah'),
        }

        # ------------------------------------------------------------------
        # Main loop
        # ------------------------------------------------------------------
        while i < n:
            text, tag = segs[i]

            if tag == 'space':
                out.append(text); i += 1; continue
            if tag == 'other':
                if text: out.append(text); prev = text
                i += 1; continue

            word_last  = is_last_arab(i)
            waqaf_word = word_last and apply_waqaf
            ni = next_arab(i)

            # --- SKIP AL (al already handled in the prefix) ---
            if text.startswith(_SKIP1) or text.startswith(_SKIP):
                is_skip1 = text.startswith(_SKIP1)
                sfx  = _SKIP1 if is_skip1 else _SKIP
                real = text[len(sfx):]
                toks = tokenize(real)

                # Find the position after alif and lām
                si = 0
                if toks and toks[0]['char'] in (ALIF, ALIF_WASHAL, '\u0671'):
                    si = 1
                lam_tok = None
                if si < len(toks) and toks[si]['char'] == LAM:
                    lam_tok = toks[si]; si += 1
                rem = toks[si:]

                if is_skip1:
                    # Sun letter: the first consonant is already in the prefix, do not double it
                    if lam_tok and lam_tok['tasydid']:
                        # لَّ (lām + shaddah): a doubled lām. If cal = LAM the prefix has written 'wal'/'fil' etc.
                        # and one more lām is needed; for another sun letter the prefix has written the consonant
                        # and rem is only what follows the lām
                        cal_char = self._char_after_lam(real) if hasattr(self, '_char_after_lam') else None
                        if cal_char == LAM:
                            # Assimilated lām with shaddah (الَّ): after a particle the prefix already contains
                            # 'walla', so rem starts at the next letter; after an ordinary word (shirāthal +
                            # ladzīna) 'l' + vowel must be inserted. Check whether the prefix already ends with
                            # the lām's vowel.
                            _prev_has_lam_vowel = prev and prev[-1] in ('a','i','u','ā','ī','ū','â','î','û')
                            if _prev_has_lam_vowel:
                                # From a particle ('walla') or an ordinary word ('shirāthalla'): rem starts at the
                                # next letter, without lām or shaddah. Mark rem[0] so that no hyphen is put before
                                # it
                                if rem:
                                    rem[0]['tasydid'] = False
                                    rem[0]['no_strip'] = True
                            else:
                                # Fallback: insert the lām with its vowel
                                rem = [{'char': LAM, 'harakat': lam_tok['harakat'],
                                        'tasydid': False}] + rem
                        else:
                            if rem:
                                rem[0]['tasydid'] = False
                    elif rem:
                        rem[0]['tasydid'] = False
                else:
                    # Otherwise the consonant needs its shaddah (if the system has no hyphen)
                    if rem and rem[0]['char'] in SYAMSIYAH:
                        if not self.ALIF_LAM_HYPHEN:
                            rem[0]['tasydid'] = True

                # Diphthong after a lām with shaddah whose vowel is already written (wal-la + يْل): wal-laili,
                # ikhtilāfil-laili
                _dift_head = ''
                if (rem and prev and prev[-1] == 'a' and len(rem) > 1
                        and rem[0]['char'] in (WAW, YA)
                        and rem[0]['harakat'] in ([SUKUN], [SUKUN_UTH]) and not rem[0]['tasydid']):
                    _d = self.get_diftong(rem[0]['char'])
                    if _d and _d.startswith('a'):
                        _dift_head = _d[1:]
                        rem = rem[1:]
                rem_alt = copy.deepcopy(rem) if (want_washal and waqaf_word) else None
                trans = _dift_head + self._trans_word(rem, waqaf_word, prev, no_lead_strip=True)
                alt = (_dift_head + self._trans_word(rem_alt, False, prev, no_lead_strip=True)
                       if rem_alt is not None else None)

                if ni >= 0:
                    ni_text = segs[ni][0]
                    raw_ni  = ni_text
                    for ps in (_SKIP1, _SKIP):
                        if raw_ni.startswith(ps): raw_ni = raw_ni[len(ps):]; break

                    # Shortening also applies to words with the article: الَّذِي اسْتَوْقَدَ → alla-dzistawqada
                    if not waqaf_word:
                        trans = self.handle_mad_gugur(trans, raw_ni)

                    # Tajwīd across words
                    tc, tc_har = self._get_tajwid_target(ni_text)
                    if tc:
                        trans = self.handle_tajwid(trans, tc, tc_har, ni_text)

                    trans = attach_next_article(trans, i, ni, waqaf_word)

                    if not waqaf_word:
                        trans = self.handle_mad_shilah(trans, ni_text)

                if self.CAPITALIZE_NAMES and self._is_proper_name(real):
                    trans = _NAME + trans
                    alt = _NAME + alt if alt is not None else None
                if alt is not None:
                    washal_last = (len(out), alt)
                emit(trans); i += 1; continue

            # --- ATTACHED PARTICLE ---
            if tag in PTAG:
                handle_partikel(*PTAG[tag], idx=i); continue

            # --- SEPARATE PARTICLE ---
            w = text.strip()
            par = PARTIKEL_STANDALONE.get(w)
            if not par and TASYDID not in w:     # فِيَّ fiyya ≠ fī
                bw = strip_harakat(w)
                matches = {v for k, v in PARTIKEL_STANDALONE.items()
                           if strip_harakat(k) == bw}
                if len(matches) == 1:
                    par = matches.pop()
            if par:
                handle_partikel(*par, idx=i); continue

            # --- DIVINE NAME ---
            jal, is_full = self.format_jalalah(text)
            if jal:
                # bismillāh always merges (ALA-LC Rule 23), also in systems that do not merge words
                _bism = bool(re.search(r'(^|[\s-])bismi?$', (prev or '').lower()))
                if is_full and self._ends_vowel(prev) and (self.JALALAH_MERGE_WORD
                                                            or (_bism and self.BISMILLAH_MERGE)):
                    while out and out[-1].strip() == '' and not self.WASHAL_SPACED:
                        out.pop()
                    jal_out = self.jalalah_context(prev, jal[1:])  # already joined, remove the initial 'a'
                else:
                    jal_out = _NAME + jal if prev == _NAME else jal

                # Article of the next word (after the divine name)
                jal_out = attach_next_article(jal_out, i, ni, waqaf_word)

                if want_washal and waqaf_word:
                    washal_last = (len(out), jal_out)
                # Divine name in pause
                if waqaf_word and jal_out:
                    if jal_out.endswith(('a','i','u')):
                        jal_out = jal_out[:-1]

                emit(jal_out); i += 1; continue

            # --- MUQAṬṬA‘ĀT (openings of sūrahs) ---
            # Recognised by the letter skeleton if the word has no vowel marks (only maddah, dagger alif,
            # shaddah): الٓمٓ Madinah = الۤمّۤ Indonesian Qur'an.
            _muq_key = strip_harakat(text.rstrip('.,'))
            if _muq_key in MUQATTAT and not any(h in text for h in _VOWEL_MARKS):
                huruf_list = MUQATTAT[_muq_key]
                names = [self.format_muqattha(h) for h in huruf_list]
                emit(' '.join(names))
                i += 1; continue

            # --- IBN/BIN ---
            _ibn_toks = None
            bare_word = strip_harakat(text).replace(ALIF_WASHAL, ALIF)\
                                           .replace(ALIF_HAMZA_ABOVE, ALIF)
            if bare_word in ('بن', 'ابن') and self.IBN_SEPARATE:
                emit('ibn'); i += 1; continue
            if bare_word in ('بن', 'ابن'):
                toks_ibn = tokenize(text)
                starts_alif = toks_ibn and toks_ibn[0]['char'] in \
                              (ALIF, ALIF_WASHAL, '\u0671', ALIF_HAMZA_ABOVE)
                # The hamzat al-waṣl of ابن is dropped only if a word precedes it
                if starts_alif and prev and prev.strip():
                    toks_ibn[0]['consumed'] = True
                while out and out[-1] == ' ':
                    out.pop()
                if not starts_alif and prev and prev.endswith(self._TANWIN_AKHIR):
                    emit('i')
                # Continue as an ordinary word: tajwīd and the article of the next word are processed too
                _ibn_toks = toks_ibn

            # --- ORDINARY WORD ---
            toks = _ibn_toks if _ibn_toks is not None else tokenize(text)
            if not toks:
                # no Arabic letter: marks (leftovers, a stray ۛ, marks attached to «]» or a Latin letter) are
                # dropped, other characters stay
                emit(''.join(c for c in text if not is_harakat(c) and c != TATWEEL)); i += 1; continue

            # Hamzat al-waṣl is dropped if the previous text ends in a vowel or an assimilation hyphen
            _prev_ok = self._ends_vowel(prev) or (prev and prev.endswith("-"))
            if (self.ALIF_WASHAL_ELISION and _ibn_toks is None
                    and toks and toks[0]['char'] in (ALIF, ALIF_WASHAL, '\u0671')
                    and not toks[0]["harakat"]
                    and _prev_ok):
                toks[0]["consumed"] = True
                while out and out[-1] == " " and not self.WASHAL_SPACED:
                    out.pop()
            # Copy the tokens if this word has a mu‘ānaqah sign (SMALL_HIGH_THREE_DOTS): the first _trans_word
            # changes them, and the second needs fresh ones.
            _toks_orig = None
            if SMALL_HIGH_THREE_DOTS in text:
                _toks_orig = copy.deepcopy(toks)

            toks_alt = (copy.deepcopy(toks) if (want_washal and waqaf_word
                                                and SMALL_HIGH_THREE_DOTS not in text) else None)
            trans = self._trans_word(toks, waqaf_word, prev)
            alt = self._trans_word(toks_alt, False, prev) if toks_alt is not None else None

            if ni >= 0:
                ni_text = segs[ni][0]
                raw_ni  = ni_text
                for ps in (_SKIP1, _SKIP):
                    if raw_ni.startswith(ps): raw_ni = raw_ni[len(ps):]; break

                if not waqaf_word:
                    trans = self.handle_mad_gugur(trans, raw_ni)

                # Tanwīn before hamzat al-waṣl: nūn with kasrah, then the article merges as usual (مُحَمَّدٍ
                # النَّبِيِّ → muḥammadinin nabiyy). Tajwīd across words does not apply, because the hamzah
                # separates the nūn from the letter after the article.
                _tanwin_washal = (self.TANWIN_WASHAL_NUN and not waqaf_word
                                  and trans.endswith(self._TANWIN_AKHIR)
                                  and self._next_is_alwashal(raw_ni))
                if _tanwin_washal:
                    trans += 'i'

                tc, tc_har = self._get_tajwid_target(ni_text)
                if tc and not _tanwin_washal:
                    trans = self.handle_tajwid(trans, tc, tc_har, ni_text)

                trans = attach_next_article(trans, i, ni, waqaf_word)

                if not waqaf_word:
                    trans = self.handle_mad_shilah(trans, ni_text)

            if self.CAPITALIZE_NAMES and self._is_proper_name(text):
                trans = _NAME + trans
                alt = _NAME + alt if alt is not None else None
            if alt is not None:
                washal_last = (len(out), alt)

            # Mu'anaqah
            if SMALL_HIGH_THREE_DOTS in text:
                muanaqah_count += 1
                if muanaqah_count % 2 == 0:
                    if not waqaf_word:
                        # Use the unchanged toks_orig
                        toks_for_waqaf = _toks_orig if _toks_orig is not None else toks
                        trans = self._trans_word(toks_for_waqaf, True, prev)
                    if trans and not trans.endswith((',', '.', ';')):
                        trans += ','

            emit(trans); i += 1

        if not want_washal:
            return ''.join(out)
        if washal_last is None:
            return ''.join(out), None
        k, alt = washal_last
        return ''.join(out), ''.join(out[:k] + [alt] + out[k + 1:])

    def _trans_word(self, toks: list, waqaf=False, prev='', no_lead_strip=False) -> str:
        """Transliterate the tokens of one word."""
        result = ''
        i = 0
        n = len(toks)
        word_init = True
        if self.IDGHAM_MUTAJANISAIN:
            self._apply_idgham_in_word(toks)
        else:
            self._drop_idgham_tasydid(toks)

        # --- Article at the start of the token ---
        # Including alif + fatḥah (اَلْ), the article at the start of a sentence
        _alif_is_al = (
            n >= 2
            and toks[0]['char'] in (ALIF, ALIF_WASHAL, '\u0671')
            and toks[1]['char'] == LAM
            and (not toks[0]['harakat']
                 or toks[0]['harakat'] == [FATHAH])  # alif + fatḥah is also the article
            # الْ + sun letter without shaddah = a root lām (الْتَقَى iltaqā), not the article
            and not (n >= 3 and toks[1]['harakat'] in ([SUKUN], [SUKUN_UTH])
                     and toks[2]['char'] in SYAMSIYAH and toks[2]['char'] != LAM
                     and not toks[2]['tasydid'])
            and not self._lam_not_article(toks)
        )
        if (n >= 2
                and not toks[0].get('consumed')
                and _alif_is_al):
            lam = toks[1]
            if n >= 3 and toks[2]['char'] in SYAMSIYAH:
                if lam['tasydid']:
                    v = self.get_vowel_short(lam['harakat']) or 'a'
                    # An initial relative pronoun (الَّذِي, الَّتِي, اللَّاتِي, اللَّائِي) stays «allażī», as
                    # Kemenag writes; other lāms with shaddah take a hyphen: al-lail, al-lu’lu’ (LPMQ)
                    _maushul = n >= 3 and toks[2]['char'] in ('ذ', 'ت', ALIF, YA_HAMZA)
                    result += ('al-l' if self.ALLADZI_HYPHEN and not _maushul else 'all') + v
                else:
                    syam_lat = self.get_cons(toks[2]['char'])
                    _art = self.format_alif_lam(True, syam_lat)
                    result += _art
                    # The article already contains its sun letter (as-, AA/OO «azh-») → do not double it again
                    if (self.ALIF_LAM_HYPHEN or not self.SYAMSIYAH_ASSIMILATION
                            or _art.endswith(syam_lat + '-')):
                        toks[2]['tasydid'] = False
                    else:
                        toks[2]['tasydid'] = True
            else:
                result += self.format_alif_lam(False, '')
            i = 2
            # Uthmani ٱلَّيۡلِ: one lām with shaddah = lām of the article + lām of the word → the second lām is
            # still read
            if lam['tasydid'] and lam['harakat'] and not (n >= 3 and toks[2]['char'] in SYAMSIYAH):
                lam['tasydid'] = False
                i = 1
            word_init = bool(self.ARTICLE_HAMZA_HIDDEN and n >= 3
                             and toks[2]['char'] in (ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW, HAMZA))
        elif (n >= 3 and toks[0].get('consumed') and _alif_is_al and not toks[1]['tasydid']
              and not self.SYAMSIYAH_ASSIMILATION):
            # The hamzat al-waṣl of the article is dropped after a vowel in a system WITHOUT assimilation: the lām
            # is written on its own and the sun letter is not doubled — «-il-raḥmān»
            result += 'l' + ('-' if self.ALIF_LAM_HYPHEN else '')
            if toks[2]['char'] in SYAMSIYAH:
                toks[2]['tasydid'] = False
            i = 2
            word_init = bool(self.ARTICLE_HAMZA_HIDDEN
                             and toks[2]['char'] in (ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW, HAMZA))

        while i < n:
            tok = toks[i]
            if tok.get('consumed'):
                i += 1; continue

            char    = tok['char']
            harakat = tok['harakat']
            tasydid = tok['tasydid']

            # Idghām of identical letters inside a word: an unvowelled letter right before the SAME letter with
            # shaddah merges into it — يُوَجِّههُّ yuwajjihhu, ءٰۤاللّٰهُ āllāhu
            if (i + 1 < n and not tasydid and char not in (ALIF, WAW, YA, ALIF_MAQSU)
                    and all(h in (SUKUN, SUKUN_UTH) for h in harakat)
                    and not toks[i + 1].get('consumed') and toks[i + 1]['char'] == char and toks[i + 1]['tasydid']):
                i += 1; continue

            # Whether this is the last active token. An alif maqṣūrah without a mark is not active either: هُدًى
            # in pause → hudā
            is_last_active = all(
                toks[j].get('consumed') or
                (toks[j]['char'] in (ALIF, WAW, YA, ALIF_MAQSU)
                 and not toks[j]['harakat'] and not toks[j]['tasydid'])
                for j in range(i+1, n)
            )
            suppress = waqaf and is_last_active

            # --- Hamzah / alif at the start of a word ---
            if word_init and char in (HAMZA, ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW,
                                       ALIF_WASHAL, ALIF):
                if tok.get('consumed'):
                    i += 1; continue
                v = self.get_vowel_short(harakat)
                if v in ('SILENT', 'SILENT_SUKUN'):
                    if char in (HAMZA, ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW):
                        result += self.hamzah_latin(False)
                    word_init = False; i += 1; continue
                if not v and char in (ALIF, ALIF_WASHAL, '\u0671'):
                    # Default vowel of hamzat al-waṣl
                    v = 'i'
                    # unvowelled second letter: ordinary or Uthmani sukun, or no mark (Qur'anic ikhfā’ ٱنظُرۡ)
                    if (i+2 < n and toks[i+1]['harakat'] in ([SUKUN], [SUKUN_UTH], [])
                            and not toks[i+1]['tasydid']
                            and self.get_vowel_short(toks[i+2]['harakat']) == 'u'
                            and not self._washal_kasrah_exception(toks)):
                        v = 'u'
                if not v and char == ALIF_HAMZA_BELOW:
                    # إ without a vowel: a hamzah below the alif is always kasrah by spelling, so this is not a
                    # guess.
                    v = 'i'
                if not v and char in (HAMZA, ALIF_HAMZA_ABOVE):
                    # أ/ء without a vowel: ambiguous (a or u). Do not guess, but keep the hamzah consonant.
                    result += self.hamzah_latin(False)
                    word_init = False; i += 1; continue
                if v:
                    # Extra waw: a closed group of words in which the wāw is written but not read long —
                    # أُولَٰٓئِكَ, أُولُو, etc. — found by skeleton (no marks, alif normalised). Outside the group
                    # hamzah + ḍammah + wāw is a long vowel.
                    _WAW_ZAIDA = WAW_ZAIDA   # arabic_constants
                    if v == 'u' and i + 1 < n and toks[i+1]['char'] == WAW:
                        # Bare form of the word for the lookup
                        _bare_word = ''.join(
                            t['char'] for t in toks
                        ).replace('ٱ','ا').replace('أ','ا').replace('إ','ا').replace('آ','ا')
                        _is_waw_zaida = _bare_word in _WAW_ZAIDA
                    else:
                        _is_waw_zaida = False
                    if not _is_waw_zaida:
                        v = self._try_mad(v, i, toks, suppress)
                    # Diphthong after an initial hamzah: أَوْ → aw, أَيْدِينَا → aydīnā
                    if v == 'a' and i + 1 < n and not toks[i+1].get('consumed'):
                        nc, nh = toks[i+1]['char'], toks[i+1]['harakat']
                        # Unmarked wāw/yā’ followed by the same letter with shaddah = a letter that is not read
                        # (بِأَييِّكُمُ → ayyikum), not a diphthong
                        _rasm_silent = (not nh and not toks[i+1]['tasydid'] and i + 2 < n
                                        and toks[i+2]['char'] == nc and toks[i+2]['tasydid'])
                        if (not nh or nh == [SUKUN] or nh == [SUKUN_UTH]) and not _rasm_silent:
                            dift = self.get_diftong(nc)
                            if dift:
                                v = dift
                                toks[i+1]['consumed'] = True
                    if self.INITIAL_HAMZA_WRITTEN and char in (HAMZA, ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW):
                        result += self.CONSONANTS.get(HAMZA, '\u2019')
                    if not (suppress and v in ('a','i','u')):
                        result += v
                word_init = False; i += 1; continue

            # --- Tāʾ marbūṭah ---
            if char == TA_MARBU:
                # ةْ: the writer marks the pausal reading → 'h'; ة with ۟/۠ likewise
                if waqaf or harakat in ([SUKUN], [SUKUN_UTH]) or self.get_vowel_short(harakat) == 'SILENT':
                    result += 'h'
                else:
                    v = self.get_vowel_short(harakat) or ''
                    result += 't' + ('' if (suppress and v in ('a','i','u')) else v)
                word_init = False; i += 1; continue

            # --- Alif maqṣūrah / alif maddah ---
            consonant = None
            vowel = self.get_vowel_short(harakat)
            if char == ALIF_MAD and not word_init:
                # آ inside a word = hamzah + long alif: القُرْآن → qur’ān
                vowel = self.MAD.get(('a', ALIF), 'ā')
                consonant = self.hamzah_latin(True)
            elif char == ALIF_MAD and word_init and self.INITIAL_HAMZA_WRITTEN:
                vowel = self.MAD.get(('a', ALIF), 'ā')               # ʾāmana
                consonant = self.CONSONANTS.get(HAMZA, '\u2019')
            elif char in (ALIF_MAQSU, ALIF_MAD):
                long_end = self._TANWIN_AKHIR + self.LONG_VOWELS
                if result and result.endswith(long_end):
                    vowel = ''
                else:
                    vowel = self.MAD.get(('a', ALIF), 'ā')
                consonant = ''

            if char in (ALIF, WAW, YA) and not harakat and not tasydid \
                    and not (word_init and char in (WAW, YA)):
                if char == ALIF and result.endswith(('ū','û','u')):
                    word_init = False; i += 1; continue
                lv = self.LONG_VOWELS
                skip = (
                    (char == YA  and result.endswith(lv[1:2] + ('î',) + self.MAD_CARRIER_EXTRA.get(YA, ()))) or
                    (char == WAW and result.endswith(lv[2:3] + ('û',) + self.MAD_CARRIER_EXTRA.get(WAW, ())))
                )
                if not skip:
                    word_init = False; i += 1; continue

            if consonant is None:
                consonant = self.get_cons(char)

            # Whether this letter is heavy (AA/OO: fatḥah → O), computed from the output before this letter
            tafk = self._tafkhim(char, harakat, result)

            # Hamzah → the system's sign (AA/OO: «-» if vowelled, «'» if not)
            HAMZAH_LATIN = self.hamzah_latin(True)
            # ؤ/ئ is always a hamzah inside the reading (also after a dropped hamzat al-waṣl: ٱئۡتُونِى)
            _is_hamzah = (char in (HAMZA, ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW, WAW_HAMZA, YA_HAMZA,
                                   HAMZA_ABOVE, HAMZA_BELOW)
                          and (not word_init or char in (WAW_HAMZA, YA_HAMZA)))
            if char == HAMZA:
                consonant = HAMZAH_LATIN
            elif char in (YA_HAMZA, WAW_HAMZA):
                consonant = HAMZAH_LATIN
            elif char == ALIF_HAMZA_BELOW and not word_init:
                consonant = HAMZAH_LATIN
            elif char == ALIF_HAMZA_ABOVE and not word_init:
                consonant = HAMZAH_LATIN
            if char in (HAMZA, ALIF_HAMZA_ABOVE, WAW_HAMZA, YA_HAMZA,
                        HAMZA_ABOVE, HAMZA_BELOW):
                if not word_init and vowel:
                    consonant = HAMZAH_LATIN

            # Waw + dagger alif → silent carrier (صَلَوٰة → shalāh), only for the closed list WAW_DAGGER_SILENT. A
            # waw with fatḥah + dagger alif (سَمَٰوَٰت) and other وٰ (Indonesian Qur'an السَّمٰوٰتِ, اسْتَوٰى) are
            # read: samāwāt, istawā.
            if (char == WAW and vowel == self.MAD.get(('a', ALIF), 'ā')
                    and FATHAH not in harakat and self._waw_dagger_silent(toks)):
                consonant = ''

            # Silent Uthmani characters
            if vowel in ('SILENT', 'SILENT_SUKUN'):
                if char in (ALIF, WAW, YA, ALIF_MAQSU):
                    word_init = False; i += 1; continue
                else:
                    vowel = None

            # Merging of long vowels (alif carrier after a long vowel)
            if not word_init and consonant == '':
                a_long = self.MAD.get(('a', ALIF), 'ā')
                if vowel == a_long:
                    if result.endswith(a_long):
                        result = result[:-len(a_long)]
                    elif result.endswith('o') and self._vowel_out('a', True) == 'o':
                        result = result[:-1]           # heavy fatḥah merges: طَغَىٰ thoghoo
                        tafk = True
                    elif result.endswith('a'):
                        result = result[:-1]

            two_char = consonant in self.TWO_CHAR
            waqf_mati = False    # filled in under «Final output» if the vowel of this letter is dropped in pause

            # --- Hyphens ---
            def strip_ok():
                # Used only with AMBIG_SEP (BaAlwi / English). A hyphen is needed only if BOTH hold:
                # 1. the two-letter consonant has its OWN vowel (open syllable), not a sukun or cluster;
                # 2. the result so far ends in a VOWEL, so the syllable boundary is unclear.
                # Needed: la-dzīna, shirā-thal, ma-gharib.
                # Not needed: yadkhulūna, nashrullah (after a consonant), maghrib (gh has a sukun).
                if not self.AMBIG_SEP: return False
                if not two_char: return False
                if not result: return False
                # Condition 1: this two-letter consonant has a vowel
                if not vowel or vowel in ('', 'SILENT', 'SILENT_SUKUN') or waqf_mati:
                    return False
                # Condition 2: the previous syllable is open too (result ends in a vowel)
                if result[-1] not in self._VOKAL_AKHIR:
                    return False
                return True
            def strip_join():
                if not result or not consonant: return False
                if result[-1] in self._VOKAL_AKHIR + ('-',): return False
                if len(result) >= 2 and result[-2:] in self.TWO_CHAR:
                    return self.HYPHEN_DIGRAPH_SAME_NEXT and consonant[0] == result[-1]
                pair = result[-1] + consonant[0]
                return pair in self.TWO_CHAR or pair in ('ny', 'ng')

            def digraph_risk():
                # ALA-LC Rule 21(a): unvowelled t/d/k/s/g/z + h could read as th/dh/kh/sh/gh/zh
                return (bool(result) and consonant[:1] == 'h'
                        and result[-1] in 'tdksgz' and result[-1:] != '-')

            def strip_ny():
                # Keep 'ny' from being read as the Indonesian digraph /ɲ/ (dun-yā, not du-nyā). Only for systems
                # written for readability (AMBIG_SEP); in the academic systems 'ny' is simply two consonants.
                if not self.AMBIG_SEP: return False
                if char != YA or not vowel or not result: return False
                for pl in (2, 1):
                    if len(result) >= pl and result[-pl:] in {'n','ny','sy','l','r'}:
                        return True
                return False

            def strip_xh():
                if not result: return False
                if result[-1] in self._VOKAL_AKHIR + ('-',): return False
                # n-y / sy-y (Nahdliyyin: dun-yâ, khasy-yah)
                if (self.HYPHEN_NY and char == YA and vowel
                        and (result[-1] == 'n' or result.endswith('sy'))):
                    return True
                if self.HYPHEN_BEFORE_H:
                    # any unvowelled letter + vowelled h/ḫ: min-hâ, tundzir-hum, sub-ḫâna; not after hamzah/‘ayn
                    # (ambi'hum)
                    return (consonant in ('h', 'ḫ') and bool(vowel)
                            and result[-1] not in ("'", '‘', '’'))
                if consonant != 'h' or not vowel: return False
                return result[-1] in {'d','s','t','k','g','z'}

            H_KONFLIK = {
                ('h','ḥ'),('dh','ḥ'),('sh','ḥ'),('th','ḥ'),('kh','ḥ'),('gh','ḥ'),
                ('ḥ','h'),('ḥ','dh'),('ḥ','th'),('ḥ','kh'),('ḥ','gh'),
                ('sh','th'),('sh','dh'),('sh','kh'),('sh','gh'),
                ('th','sh'),('th','dh'),('th','kh'),('th','gh'),
                ('dh','sh'),('dh','th'),('dh','kh'),('dh','gh'),
                ('kh','sh'),('kh','th'),('kh','dh'),('kh','gh'),
                ('gh','sh'),('gh','th'),('gh','dh'),('gh','kh'),
                ('ts','sh'),('ts','th'),('ts','dh'),
                ('sh','ts'),('th','ts'),('dh','ts'),
                ('dl','sh'),('dl','th'),('dl','dh'),('dl','kh'),
                ('sh','dl'),('th','dl'),('dh','dl'),('kh','dl'),
                # ḫ conflict (Nahdliyyin)
                ('h','\u1e2b'),('dh','\u1e2b'),('sh','\u1e2b'),('th','\u1e2b'),
                ('\u1e2b','h'),('\u1e2b','dh'),('\u1e2b','sh'),('\u1e2b','th'),
            }

            def strip_h_konflik():
                if not self.HYPHEN_H_KONFLIK: return False
                if not result: return False
                if result[-1] in self._VOKAL_AKHIR + ('-',): return False
                for pl in (2, 1):
                    if len(result) >= pl and (result[-pl:], consonant) in H_KONFLIK:
                        return True
                return False

            # --- Shaddah ---
            if (tasydid and self.NISBA_TA_LONG and char in (YA, WAW) and toks[-1]['char'] == TA_MARBU
                    and result.endswith('i' if char == YA else 'u')):
                result = result[:-1] + ('ī' if char == YA else 'ū')   # al-ḥanafīya, nubūwa
                tasydid = False
            if tasydid:
                if two_char and self.TASYDID_DIGRAPH_HYPHEN:
                    result += consonant + '-' + consonant
                else:
                    result += consonant + consonant
                if vowel and vowel not in ('SILENT', 'SILENT_SUKUN'):
                    vowel = self._try_mad(vowel, i, toks, suppress)
                    if vowel == 'a' and i+1 < n:
                        nxt = toks[i+1]
                        if not nxt.get('consumed'):
                            nc, nh = nxt['char'], nxt['harakat']
                            if not nh or nh == [SUKUN] or nh == [SUKUN_UTH]:
                                dift = self.get_diftong(nc)
                                if dift:
                                    vowel = dift
                                    nxt['consumed'] = True
                    # Pause: same as for ordinary letters below — short vowels and tanwīn kasr/ḍamm are dropped,
                    # tanwīn fatḥ → ā, long vowels stay
                    if suppress and vowel in ('a', 'i', 'u', 'in', 'un', 'im', 'um'):
                        vowel = ''
                    elif suppress and vowel in ('an', 'am'):
                        vowel = self.MAD.get(('a', ALIF), 'ā')
                    result += self._vowel_out(vowel, tafk)
                word_init = False; i += 1; continue

            # --- Iqlāb inside a word (unvowelled nūn + vowelled bā’), per system ---
            if (self.IQLAB_IN_WORD and vowel is None and char == NUN
                    and harakat in ([SUKUN], [SUKUN_UTH]) and i + 1 < n):
                nxt = toks[i+1]
                if (not nxt.get('consumed') and nxt['char'] == BA
                        and nxt['harakat'] and nxt['harakat'][0] not in (SUKUN, SUKUN_UTH)):
                    result += 'm'
                    word_init = False; i += 1; continue

            # --- Special ikhfā’ for an unvowelled nūn inside a word (yangqudlûna, mingkum), per system ---
            if (vowel is None and char == NUN and not tasydid and i + 1 < n
                    and not toks[i+1].get('consumed') and toks[i+1]['harakat']):
                ikh = self.handle_ikhfa(toks[i+1]['char'])
                if ikh is not None:
                    result += ikh
                    word_init = False; i += 1; continue

            # --- No vowel (sukun) ---
            if vowel is None:
                if char not in (ALIF, WAW, YA) or (word_init and char in (WAW, YA)):
                    if self.HYPHEN_MISREAD_ONLY:
                        pfx = '-' if (strip_ok() or strip_join()) else ''
                    else:
                        pfx = '-' if (strip_ok() or strip_h_konflik()) else ''
                    if self.DIGRAPH_PRIME:
                        pfx = self.DIGRAPH_PRIME if digraph_risk() else ''
                    if self.NO_DIGRAPH_SEP:
                        pfx = ''
                    if _is_hamzah:
                        consonant = self.hamzah_latin(False)
                    _sep = self.sep_before(result, consonant)
                    if _sep is not None:
                        pfx = _sep
                    result += pfx + consonant
                word_init = False; i += 1; continue

            # --- Uthmani iqlāb: SMALL_HIGH_MEEM on nūn → 'm' ---
            if char == NUN and vowel == 'm':
                result += 'm'
                word_init = False; i += 1; continue

            # --- Long vowels ---
            if vowel in ('a','i','u') and i+1 < n:
                vowel = self._try_mad(vowel, i, toks, suppress)

            # --- Diphthongs ---
            if vowel == 'a' and i+1 < n:
                nxt = toks[i+1]
                if not nxt.get('consumed'):
                    nc, nh = nxt['char'], nxt['harakat']
                    if not nh or nh == [SUKUN] or nh == [SUKUN_UTH]:
                        dift = self.get_diftong(nc)
                        if dift:
                            vowel = dift
                            nxt['consumed'] = True

            # --- Final output ---
            v_out = vowel
            if suppress:
                if char == 'ه' and self.WAQF_SHILAH_GUGUR and (SMALL_WAW in harakat or SMALL_YEH in harakat):
                    v_out = ''          # the ṣilah is not read in pause: بِهٖ. bih (NU), bih(ī) (Kemenag)
                # tanwīn with small mīm (am/im/um, Qur'anic iqlāb: مَّسَدِۭ) is dropped like ordinary tanwīn
                elif vowel in ('an', 'am'):
                    v_out = self.MAD.get(('a', ALIF), 'ā')
                elif vowel in ('a','i','u','in','un','im','um'):
                    v_out = ''
                waqf_mati = not v_out
            if self.HYPHEN_MISREAD_ONLY:
                pfx = '-' if (strip_ok() or strip_join()) else ''
            else:
                pfx = '-' if (strip_ok() or strip_ny() or strip_h_konflik() or strip_xh()) else ''
            if self.DIGRAPH_PRIME:
                pfx = self.DIGRAPH_PRIME if digraph_risk() else ''
            if self.NO_DIGRAPH_SEP:
                pfx = ''
            _sep = self.sep_before(result, consonant)
            if _sep is not None:
                pfx = _sep
            v_out = self._vowel_out(v_out, tafk)
            if _is_hamzah and not v_out:
                consonant = self.hamzah_latin(False)    # a hamzah whose vowel is dropped in pause
            result += pfx + consonant + v_out

            word_init = False; i += 1

        # Remove leftover Uthmani characters
        result = re.sub(r'[\u06D6-\u06ED]', '', result)
        return result

    # =========================================================================
    # INTERNAL HELPERS
    # =========================================================================

    def _try_mad(self, vowel: str, i: int, toks: list, suppress: bool) -> str:
        """Try to turn a short vowel into a long one with the next token.
        Returns the converted vowel (or the short one if there is no long vowel).
        """
        if i+1 >= len(toks):
            return vowel
        nxt = toks[i+1]
        if nxt.get('consumed'):
            return vowel
        nc, nh = nxt['char'], nxt['harakat']
        is_mad_har = not nh or nh == [SUKUN] or MADDAH_ABOVE in nh
        mad_v = self.get_mad(vowel, nc)
        # Blocker: only an ALIF with sukun can be a silent Uthmani carrier; WAW with sukun after ḍammah = ū and YA
        # with sukun after kasrah = ī are real long vowels
        is_uthmani_silent = (
            RECTANGULAR_ZERO in nh or ROUND_ZERO in nh or
            (SUKUN in nh and nc == ALIF)
        ) and MADDAH_ABOVE not in nh
        if mad_v and is_mad_har and not is_uthmani_silent:
            nxt['consumed'] = True
            return mad_v
        return vowel

    @functools.cached_property
    def _VOKAL_AKHIR(self) -> tuple:
        """Final Latin letters that mark an open syllable (short and long vowels, imālah).
        Computed once per object from the class switches; switches are set on the class and not changed
        afterwards.
        """
        return ('a', 'i', 'u') + self.LONG_VOWELS + ((self.IMALAH_VOWEL[-1],) if self.IMALAH_VOWEL else ())

    @functools.cached_property
    def _TANWIN_AKHIR(self) -> tuple:
        """Tanwīn sounds in the output; systems with a heavy fatḥah (AA/OO) also have «on» (khoiron)."""
        tebal = self._vowel_out('an', True)
        return ('an', 'in', 'un') + ((tebal,) if tebal != 'an' else ())

    def _ends_vowel(self, s: str) -> bool:
        if not s: return False
        return s[-1] in self._VOKAL_AKHIR

    def _next_is_alwashal(self, raw: str) -> bool:
        if not raw: return False
        for pfx in (_SKIP1, _SKIP):
            if raw.startswith(pfx):
                raw = raw[len(pfx):]
                break
        if not raw: return False
        c0 = raw[0]
        if c0 == ALIF_WASHAL: return True
        if c0 in (ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW): return False
        if c0 == ALIF:
            if len(raw) < 2 or raw[1] not in (FATHAH, KASRAH, DHAMMAH):
                return True
        return False

    def _is_al_start(self, word: str) -> bool:
        bare = strip_harakat(word).replace(ALIF_WASHAL, ALIF)
        if not (len(bare) > 2 and bare[:2] == ALIF + LAM):
            return False
        # An alif with kasrah/ḍammah = hamzat al-qaṭ‘ without its sign (اِلهَ ilāha, اُمَّة); the article never
        # has kasrah or ḍammah
        raw = word
        for pfx in (_SKIP1, _SKIP):
            if raw.startswith(pfx):
                raw = raw[len(pfx):]
                break
        if len(raw) > 1 and raw[0] == ALIF and raw[1] in (KASRAH, DHAMMAH):
            return False
        if self._lam_not_article(tokenize(raw)):
            return False
        return not self._lam_is_root(word)

    @staticmethod
    def _waw_dagger_silent(toks: list) -> bool:
        """Whether this word contains a silent وٰ (WAW_DAGGER_SILENT), after removing the prefixes و ف ب ك ل أ and
        al-.
        """
        bare = ''.join(t['char'] for t in toks).translate(
            {ord(a): ALIF for a in (ALIF_WASHAL, ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW, ALIF_MAD)})
        return any(bare.endswith(w) and re.fullmatch('[اوفبكل]{0,4}', bare[:-len(w)])
                   for w in WAW_DAGGER_SILENT)

    @staticmethod
    def _lam_not_article(toks: list) -> bool:
        """Alif + lām that is certainly NOT the article, judged by the marks on the lām (tokens from the start of
        the word):
        - a lām with a short vowel and no shaddah: the lām of the article never has one —
          اَلَمْ alam, اَلَا alā, اَلِيْمٌ alīm, اَلَسْتُ alastu (Kemenag: a vowelled alif = hamzat al-qaṭ‘);
        - alif with fatḥah + lām with shaddah not followed by ذ/ت: the relative pronouns الَّذِي/الَّتِي are the
          only
          words with the article written with one lām (اللَّيْل has two) — اَلَّا allā, اَلَّفَ allafa, اَلَّنْ
          allan.
        """
        if len(toks) < 2 or toks[0]['char'] not in (ALIF, ALIF_WASHAL) or toks[1]['char'] != LAM:
            return False
        lam = toks[1]
        if not lam['tasydid']:
            return any(h in lam['harakat'] for h in (FATHAH, KASRAH, DHAMMAH, TANWIN_FAT, TANWIN_KAS, TANWIN_DHA))
        return (FATHAH in toks[0]['harakat'] and len(toks) > 2 and toks[2]['char'] not in ('ذ', 'ت'))

    @staticmethod
    def _lam_is_root(word: str) -> bool:
        """الْ + sun letter WITHOUT shaddah = a root lām (pattern ifta‘ala: الْتَقَى iltaqā), not the article: the
        lām of the article always merges before a sun letter (التَّ…).
        """
        raw = word
        for pfx in (_SKIP1, _SKIP):
            if raw.startswith(pfx):
                raw = raw[len(pfx):]
                break
        k = raw.find(LAM)
        if k < 0:
            return False
        j = k + 1
        lam_marks = ''
        while j < len(raw) and is_harakat(raw[j]):
            lam_marks += raw[j]; j += 1
        if SUKUN not in lam_marks and SUKUN_UTH not in lam_marks:
            return False
        if j >= len(raw) or raw[j] not in SYAMSIYAH or raw[j] == LAM:
            return False
        m = j + 1
        marks = ''
        while m < len(raw) and is_harakat(raw[m]):
            marks += raw[m]; m += 1
        return TASYDID not in marks

    def _char_after_lam(self, word: str) -> str | None:
        raw = word
        for pfx in (_SKIP1, _SKIP):
            if raw.startswith(pfx):
                raw = raw[len(pfx):]
                break
        bare = strip_harakat(raw).replace(ALIF_WASHAL, ALIF)
        if not (len(bare) > 2 and bare[:2] == ALIF + LAM):
            return None
        lam_found = False
        skip_set = {ALIF, ALIF_WASHAL, '\u0671', ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW}
        prev_was_lam = False
        for c in raw:
            if c in skip_set and not lam_found: continue
            if c == LAM and not lam_found:
                lam_found = True
                prev_was_lam = True
                continue
            if prev_was_lam:
                if c == TASYDID:
                    # Lām with shaddah = doubled assimilated lām (الَّ); the assimilated consonant is the LĀM
                    # itself
                    return LAM
                prev_was_lam = (c in (FATHAH, KASRAH, DHAMMAH))
            if lam_found and (is_arabic(c) or c == TA_MARBU) and not is_harakat(c):
                return c
        return None

    def _get_tajwid_target(self, word: str) -> tuple:
        """The (char, harakat) of the first letter of a word (target of tajwīd)."""
        raw = word
        for pfx in (_SKIP1, _SKIP):
            if raw.startswith(pfx):
                raw = raw[len(pfx):]
                break
        if self._is_al_start(raw):
            cal = self._char_after_lam(raw)
            if cal and cal in raw[2:]:
                try:
                    idx = raw.index(cal, 2)
                    har = []
                    j = idx + 1
                    while j < len(raw) and is_harakat(raw[j]):
                        har.append(raw[j]); j += 1
                    return cal, har
                except ValueError:
                    pass
            return cal, None
        skip_set = {ALIF, ALIF_WASHAL, '\u0671', ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW}
        for idx, c in enumerate(raw):
            if (is_arabic(c) or c == TA_MARBU) and c not in skip_set:
                har = []
                j = idx + 1
                while j < len(raw) and is_harakat(raw[j]):
                    har.append(raw[j]); j += 1
                return c, har
        return None, None
