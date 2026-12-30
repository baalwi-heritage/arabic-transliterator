"""Indonesian AA/OO: long vowels are doubled (aa, ii, uu) and heavy a is written o/oo.

Profile: https://doi.org/10.5281/zenodo.25661393
"""

import re

from arabic_transliterator.arabic_constants import (WAW_ZAIDA,
    ALIF, ALIF_MAD, ALIF_MAQSU, ALIF_WASHAL, YA, WAW, HAMZA,
    ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW, YA_HAMZA, WAW_HAMZA,
    HAMZA_ABOVE, HAMZA_BELOW,
    FATHAH, KASRAH, DHAMMAH, SUKUN, SUKUN_UTH, TASYDID,
    TANWIN_FAT, TANWIN_KAS, TANWIN_DHA,
    TANWIN_FAT_SEQ, TANWIN_KAS_SEQ, TANWIN_DHA_SEQ,
    SUPERSCRIPT_ALIF, SMALL_WAW, SMALL_YEH, SMALL_HIGH_YEH,
    SMALL_HIGH_MEEM, MADDAH_ABOVE, RECTANGULAR_ZERO, ROUND_ZERO,
    LAM, NUN, BA, TA_MARBU, SYAMSIYAH,
)
from arabic_transliterator.systems.base import BaseSystem
from arabic_transliterator.engine import tokenize, strip_harakat, is_arabic, is_harakat

APOSTROF = "'"   # U+0027, for ‘ayn and unvowelled hamzah

# Heavy (isti‘lā’) letters: fatḥah → O
ISTILA = frozenset('خغقصضطظ')

# Letters written with two Latin letters in this system, used for clusters of three consonants
DIGRAF_SET = {'ts', 'dz', 'sy', 'kh', 'gh', 'sh', 'dh', 'th', 'zh'}


# أَنْ + لَا (also اَنْ, أَن لَّا, لَآ), optionally with و/ف, only if another word follows
_AN_LAA = re.compile('((?:^|(?<![\u0600-\u06FF]))(?:[\u0648\u0641]\u064E)?)[\u0623\u0627]\u064E\u0646[\u0652\u06E1]?\\s+'
                     '\u0644(?:\u0651?\u064E|\u064E\u0651)(?:\u0627[\u0653\u06E4]?|\u0622)(?=\\s+[\u0621-\u064A\u0671])')


class IndonesianAAOO(BaseSystem):

    system_id    = 'aaoo'
    display_name = 'AA/OO'

    CONSONANTS = {
        'ب': 'b',      'ت': 't',      'ث': 'ts',     'ج': 'j',
        'ح': 'h',      'خ': 'kh',     'د': 'd',      'ذ': 'dz',
        'ر': 'r',      'ز': 'z',      'س': 's',      'ش': 'sy',
        'ص': 'sh',     'ض': 'dh',     'ط': 'th',     'ظ': 'zh',
        'ع': APOSTROF, 'غ': 'gh',     'ف': 'f',      'ق': 'q',
        'ك': 'k',      'ل': 'l',      'م': 'm',      'ن': 'n',
        'و': 'w',      'ه': 'h',      'ء': '',        'ي': 'y',
        'ة': 'h',
    }

    # TWO_CHAR is used by the base class for shaddah (the pair is written twice) and for hyphens
    TWO_CHAR = {'ts', 'dz', 'sy', 'kh', 'gh', 'sh', 'dh', 'th', 'zh'}

    # Long vowels, light form (AA/II/UU). The heavy form (OO) is handled in get_mad and get_vowel_short
    MAD = {
        ('a', ALIF):     'aa',
        ('a', ALIF_MAQSU): 'aa',
        ('a', ALIF_MAD): 'aa',
        ('i', YA):       'ii',
        ('u', WAW):      'uu',
    }

    LONG_VOWELS  = ('aa', 'ii', 'uu', 'oo')
    DIFTONG_WAW  = 'au'   # heavy → 'ou', handled in get_diftong
    DIFTONG_YA   = 'ai'   # heavy → 'oi', handled in get_diftong

    ALIF_LAM_HYPHEN   = False
    LPMQ_WAQF_BRACKET = False
    AMBIG_SEP         = True
    CAPITALIZE_FIRST  = True
    # No mad ṣilah: bihi, lahu, ‘alaihi — the ṣilah sign (بِهِۦ, Indonesian Qur'an بِهٖ) is ignored too
    MAD_SHILAH        = False
    TANWIN_WASHAL_NUN = True
    TASYDID_DIGRAPH_HYPHEN = False   # akhkhortu; asy-syams keeps its hyphen: it belongs to the article
    IQLAB_IN_WORD     = True      # jambii
    IMALAH_VOWEL      = 'ee'      # majreehaa (long vowels are doubled)
    SIN_SAD_MARK      = True      # yabsuthu
    PARTICLE_SPLIT = frozenset({'fa'})   # fa zaadahum; bi/li stay joined

    # =========================================================================
    # OVERRIDE: format_alif_lam — al- only when it stands alone
    # =========================================================================

    def format_alif_lam(self, is_syamsiyah: bool, syam_lat: str) -> str:
        """The article on its own always takes al- (moon letters).
        Sun letters: 'a' + consonant + '-' so that the double consonant is clear.
        The hyphen is used ONLY here, when no particle precedes the article.
        """
        if is_syamsiyah:
            return 'a' + syam_lat + '-'   # azh-zhoolimiin, ash-shiroothol
        else:
            return 'al-'

    def format_partikel_al(self, partikel: str, cal: str, is_syamsiyah: bool) -> str:
        """Particle + article takes no hyphen: minal hamdu, wazh zhoolimiin, not minal-hamdu or wazh-zhoolimiin."""
        base = 'fi' if partikel in ('fī', 'fî', 'fii') else partikel   # fii = fī in AA/OO
        syam_lat = self.get_cons(cal) if cal else ''

        if is_syamsiyah:
            if self._ends_vowel(base):
                return base + syam_lat          # no separator
            penghubung = 'i' if base == self.ain_an() else 'a'
            return base + penghubung + syam_lat
        else:
            if self._ends_vowel(base):
                return base + 'l'               # no separator
            penghubung = 'i' if base == self.ain_an() else 'a'
            return base + penghubung + 'l'

    # =========================================================================
    # HEAVY-LETTER HELPERS
    # =========================================================================

    def _is_istila(self, char: str) -> bool:
        """Whether this is a heavy (isti‘lā’) letter."""
        return char in ISTILA

    def _is_ra_tafkhim(self, char: str, harakat: list, prev_vowel: str = None) -> bool:
        """Whether this rā’ is heavy:
        - with fatḥah or tanwīn fatḥ → heavy
        - with sukun after fatḥah or ḍammah → heavy
        - with kasrah → light
        - with sukun after kasrah → light
        """
        if char != 'ر':
            return False
        if KASRAH in harakat:
            return False
        # Rā’ with sukun or without a mark → look at the previous vowel
        if not harakat or harakat[0] in (SUKUN, SUKUN_UTH):
            if prev_vowel in ('a', 'aa', 'u', 'uu', 'au', 'ou', 'o', 'oo'):
                return True
            return False
        # Vowelled rā’: heavy with fatḥah or ḍammah (including tanwīn)
        FATHAH_VARIANTS = {FATHAH, TANWIN_FAT, '\u0657', '\u065e'}  # tanwīn fatḥ + sequential form
        DHAMMAH_VARIANTS = {DHAMMAH, TANWIN_DHA, '\u065e'}
        for h in harakat:
            if h in FATHAH_VARIANTS or h in DHAMMAH_VARIANTS:
                return True
        return False

    def _fathah_is_tafkhim(self, char: str, harakat: list, prev_vowel: str = None) -> bool:
        """Whether the fatḥah on this token is written O (heavy letters or heavy rā’)."""
        if self._is_istila(char):
            return True
        if self._is_ra_tafkhim(char, harakat, prev_vowel):
            return True
        return False

    # =========================================================================
    # OVERRIDE: get_mad
    # =========================================================================

    def get_mad(self, short_vowel: str, next_char: str,
                tafkhim: bool = False) -> str | None:
        """AA/OO version: takes a flag that chooses AA or OO."""
        base_mad = self.MAD.get((short_vowel, next_char))
        if base_mad is None:
            return None
        if tafkhim and base_mad == 'aa':
            return 'oo'
        return base_mad

    # =========================================================================
    # OVERRIDE: get_diftong
    # =========================================================================

    def get_diftong(self, next_char: str, tafkhim: bool = False) -> str | None:
        """Diphthong: AI/AU normally, OI/OU when heavy."""
        if next_char == WAW:
            return 'ou' if tafkhim else 'au'
        if next_char == YA:
            return 'oi' if tafkhim else 'ai'
        return None

    # =========================================================================
    # OVERRIDE: format_jalalah — strictly heavy or light
    # =========================================================================

    def format_jalalah(self, word: str) -> tuple[str | None, bool]:
        """Divine name: heavy ALLOOH after fatḥah/ḍammah, light ALLAAH after kasrah."""
        bare = strip_harakat(word).replace('\u0671', ALIF)\
                                  .replace(ALIF_HAMZA_ABOVE, ALIF)\
                                  .replace(ALIF_HAMZA_BELOW, ALIF)

        is_full      = (bare == 'الله')
        is_allahumma = (bare == 'اللهم')
        is_partial   = (bare == 'لله')
        qasam = {'تالله': ('ta', 'oo'), 'ابالله': ('abi', 'aa')}.get(bare)
        if qasam:
            base_out = qasam[0] + 'll' + qasam[1] + 'h'
            for c in reversed(word):
                if c == KASRAH:  return base_out + 'i', False
                if c in (FATHAH, DHAMMAH) or (is_arabic(c) and not is_harakat(c)): break
            return base_out, False

        # لَّهُ on its own (idghām sign in the Qur'an) is not the divine name; see the note in
        # BaseSystem.format_jalalah.
        if not (is_full or is_partial or is_allahumma):
            return None, False

        # Heavy or light is decided by the vowel BEFORE the lām of the divine name, not by its own case ending.
        # On its own or at the start: heavy (Allooh); لله = li + name → light (lillaah). When joined to a previous
        # word, jalalah_context() adjusts it to that word's final vowel.
        a_long = 'aa' if is_partial else 'oo'

        if is_allahumma:
            return 'all' + a_long + 'humma', True

        if is_full: base_out = 'all' + a_long + 'h'
        else:       base_out = 'lill' + a_long + 'h'

        # Add the final vowel (i‘rāb)
        for c in reversed(word):
            if c == KASRAH:  return base_out + 'i', is_full
            if c == FATHAH:  return base_out + 'a', is_full
            if c == DHAMMAH: return base_out + 'u', is_full
            if is_arabic(c) and not is_harakat(c): break

        return base_out, is_full

    def jalalah_context(self, before: str, jal: str) -> str:
        """Light lām after kasrah (bismillaah, qulillaahumma), heavy after fatḥah/ḍammah (wallooh, rohmatullooh);
        AA/OO profile §14.
        """
        last = next((c for c in reversed(before) if c in 'aiuoāīū'), '')
        if last in ('i', 'ī'):
            return jal.replace('lloo', 'llaa', 1)
        if last:
            return jal.replace('llaa', 'lloo', 1)
        return jal

    # =========================================================================
    # OVERRIDE: format_muqattha
    # =========================================================================

    def format_muqattha(self, char: str) -> str:
        """AA/OO names of the muqaṭṭa‘āt letters."""
        AO = {
            ALIF: 'Alif', 'ب': 'Baa',  'ت': 'Taa',  'ث': 'Tsaa',
            'ج':  'Jim',  'ح': 'Haa',  'خ': 'Khaa', 'د': 'Daal',
            'ذ':  'Dzaal','ر': 'Roo',  'ز': 'Zaai', 'س': 'Siin',
            'ش':  'Syiin','ص': 'Shood','ض': 'Dhood','ط': 'Thoo',
            'ظ':  'Zhoo', 'ع': APOSTROF+'Ain', 'غ': 'Ghoin', 'ف': 'Faa',
            'ق':  'Qoof', 'ك': 'Kaaf', 'ل': 'Laam', 'م': 'Miim',
            'ن':  'Nuun', 'و': 'Waaw', 'ه': 'Haa',  'ء': 'Hamzah',
            'ي':  'Yaa',
        }
        return AO.get(char, char)

    # =========================================================================
    # OVERRIDE: handle_tajwid — no ikhfā’ or idghām, only iqlāb
    # =========================================================================

    def handle_tajwid(self, latin: str, next_char: str,
                      next_harakat: list = None, next_text: str = None) -> str:
        """Only iqlāb is applied (nūn/tanwīn + bā’ → m); idghām and ikhfā’ are not shown."""
        if not latin or not next_char:
            return latin

        # Protect a final long vowel
        for lv in self.LONG_VOWELS:
            if latin.endswith('n' + lv):
                return latin

        # Iqlāb: nūn/tanwīn + bā’ → m
        if next_char == BA:
            ba_hidup = next_harakat is None or (next_harakat and next_harakat[0] != SUKUN)
            if ba_hidup:
                for s, r in [('an', 'am'), ('on', 'om'), ('in', 'im'), ('un', 'um')]:
                    if latin.endswith(s): return latin[:-len(s)] + r
                if latin.endswith('n'): return latin[:-1] + 'm'

        return latin

    def pre_decode(self, text: str) -> str:
        """أَنْ لَا → «alla», the only idghām that is written."""
        return re.sub(_AN_LAA, '\\1أَلَّ', text)


    # ي/و without a mark after a diphthong is still read, as after a long vowel
    MAD_CARRIER_EXTRA = {YA: ('oi', 'ai'), WAW: ('ou', 'au')}

    def _tafkhim(self, char: str, harakat: list, result: str) -> bool:
        """Heavy fatḥah (O) on isti‘lā’ letters and heavy rā’; the previous vowel is taken from the output."""
        prev = result[-1] if result and result[-1] in 'aiuo' else None
        return self._fathah_is_tafkhim(char, harakat, prev)

    def _vowel_out(self, vowel: str, tafk: bool) -> str:
        """Heavy: a → o, aa → oo, ai → oi, au → ou, an → on (khoiron)."""
        if not tafk:
            return vowel
        return {'a': 'o', 'aa': 'oo', 'ai': 'oi', 'au': 'ou', 'an': 'on', 'am': 'om'}.get(vowel, vowel)

    def hamzah_latin(self, voiced: bool) -> str:
        """Vowelled hamzah → hyphen + vowel (sa-ala); unvowelled hamzah → apostrophe (profile §10)."""
        return '-' if voiced else APOSTROF

    def sep_before(self, result: str, consonant: str) -> str:
        """AA/OO hyphens: unvowelled nūn + yā’/wāw, clusters of three consonants (profile §13)."""
        return self._cluster_sep(result, consonant)

    # =========================================================================
    # INTERNAL AA/OO HELPERS
    # =========================================================================

    def _cluster_sep(self, result: str, consonant: str) -> str:
        """Insert '-' in two cases:

        1. Unvowelled nūn + YA/WAW (profile §13): DUN-YAA, BUN-YAANUN, QIN-WAAN, to prevent 'nya'.
           Not r/l + ya (maryam, not mar-yam).

        2. Clusters of three consonants:
           ASH-LIH (SH+L), ASTAGH-FIRUKA (GH+F), AK-TSIR (K+TS)

        Not used when result ends in a vowel (open syllable; e = imālah majreehaa).
        """
        if not consonant or not result:
            return ''

        # --- n + y: certain consonants before a vowelled y ---
        if consonant in ('y', 'w') and result[-1].lower() == 'n':
            return '-'

        # result ends in a vowel → open syllable, no separator needed
        if result[-1].lower() in 'aiuoe':
            return ''

        # --- consonant + vowelled H after certain consonants ---
        if consonant == 'h':
            if result[-1].lower() in ('d', 's', 't', 'k', 'g', 'z'):
                return '-'

        # --- cluster of three consonants ---
        tail2 = result[-2:].lower() if len(result) >= 2 else ''
        tail1 = result[-1:].lower()
        prev_is_digraf = tail2 in DIGRAF_SET
        prev_is_cons   = tail1.isalpha() and tail1 not in 'aiuoe'
        new_is_cons    = consonant[0].lower().isalpha() and consonant[0].lower() not in 'aiuoe'

        if not new_is_cons:
            return ''

        # previous pair + new consonant
        if prev_is_digraf and new_is_cons:
            return '-'
        # previous consonant + new pair
        if prev_is_cons and consonant in DIGRAF_SET:
            return '-'
        # three single consonants in a row
        tail2_all_cons = (len(tail2) == 2 and
                          all(c.lower() not in 'aiuoe' and c.isalpha() for c in tail2))
        if tail2_all_cons and new_is_cons:
            return '-'

        return ''

    def _ends_vowel(self, s: str) -> bool:
        if not s: return False
        return s[-1].lower() in ('a', 'i', 'u', 'o', 'e')

    # =========================================================================
    # OVERRIDE: handle_mad_gugur — AA/II/UU/OO → A/I/U/O before hamzat al-waṣl
    # =========================================================================

    def handle_mad_gugur(self, latin: str, next_word_raw: str) -> str:
        """A double vowel at the end of a word (aa/ii/uu/oo) is shortened to one before the hamzat al-waṣl of the
        next word.
        """
        if not latin or not self._next_is_alwashal(next_word_raw):
            return latin
        MAD_SHORT = {
            'aa': 'a', 'ii': 'i', 'uu': 'u', 'oo': 'o',
            'ā': 'a', 'ī': 'i', 'ū': 'u',   # fall back to the base class
        }
        for long, short in MAD_SHORT.items():
            if latin.endswith(long):
                return latin[:-len(long)] + short
        return latin
