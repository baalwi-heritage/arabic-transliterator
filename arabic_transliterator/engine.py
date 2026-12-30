"""Reader: splits Arabic text into letters with their marks, and separates particles (wa, fa, bi, li, …) from words.

This module never decides the Latin output; each system in systems/ does that.
"""

import json
import os
import re
from arabic_transliterator.arabic_constants import *


# =============================================================================
# CHARACTER UTILITIES
# =============================================================================

def is_arabic(c: str) -> bool:
    """Whether the character is an Arabic letter."""
    return (
        '\u0600' <= c <= '\u06FF'
        or c == ALIF_WASHAL
        or c in (HAMZA_ABOVE, HAMZA_BELOW)
    )


def is_harakat(c: str) -> bool:
    """Whether the character is a mark (ḥarakah or another combining mark), not a letter."""
    return c in ALL_MARKS


def strip_harakat(s: str) -> str:
    """Remove all ḥarakāt and tatweel from an Arabic string."""
    return ''.join(c for c in s if not is_harakat(c) and c != TATWEEL)


# =============================================================================
# TOKENIZER
# =============================================================================

def tokenize(text: str) -> list[dict]:
    """Split Arabic text into a list of tokens.

    Each token is a dict:
        {
            'char':    str,   # a single Arabic letter
            'harakat': list,  # the marks attached to it
            'tasydid': bool,  # whether it has a shaddah
        }

    The shaddah is a separate flag because it changes how the consonant is written (doubled), not how the vowel
    is read.
    """
    tokens = []
    i = 0
    while i < len(text):
        c = text[i]

        # Tatweel is ignored
        if c == TATWEEL:
            i += 1
            continue

        # Marks without a letter (typing slips such as «الله ُأَكبَرُ», a mark at the start of a word) are
        # ignored. A small hamzah standing alone is still a hamzah (once the tatweel is removed).
        if is_harakat(c) and c not in (HAMZA_ABOVE, HAMZA_BELOW):
            i += 1
            continue

        # Arabic letters (including tāʾ marbūṭah, alif maddah, alif maqṣūrah, and hamzah)
        if (is_arabic(c) or c in (TA_MARBU, ALIF_MAD, ALIF_MAQSU,
                                   ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW,
                                   YA_HAMZA, WAW_HAMZA)):
            tok = {'char': c, 'harakat': [], 'tasydid': False}
            i += 1
            # Collect all marks attached to the letter
            while i < len(text) and is_harakat(text[i]):
                if text[i] == TASYDID:
                    # A shaddah on the first token of a word is usually Uthmani decoration; ignore it
                    if tokens:
                        tok['tasydid'] = True
                elif text[i] in ALL_HARAKAT:          # other attached marks are not read
                    tok['harakat'].append(text[i])
                i += 1
            tokens.append(tok)
        else:
            i += 1

    return tokens


# =============================================================================
# PRESPLIT — separate particles attached to the front of a word
# =============================================================================

def _rest_starts_tasydid(rest: str) -> bool:
    """Whether the first letter of 'rest' has a shaddah."""
    if len(rest) < 2:
        return False
    rest_clean = rest.lstrip(TASYDID)
    if not rest_clean:
        return False
    i = 1
    while i < len(rest_clean) and rest_clean[i] in (FATHAH, KASRAH, DHAMMAH):
        i += 1
    return i < len(rest_clean) and rest_clean[i] == TASYDID


# لَ + ا + unvowelled letter, with at least two more letters after it. A shaddah counts only on ت ط د ص (pattern
# ifta‘ala: لَاتَّخَذُوا, لَاطَّلَعَ); any other shaddah means a long alif (لَامَّة lāmmah, لَاذّ).
_LA_WASHAL = re.compile('\u0644\u064E\u0627(?:[\u0621-\u0643\u0645-\u064A][\u0652\u06E1]'
                        '|[\u062A\u0637\u062F\u0635](?:\u0651[\u064E-\u0650]|[\u064E-\u0650]\u0651))'
                        '(?:[\u0621-\u064A][\u064B-\u0653\u0670\u06D6-\u06ED]*){2}')


def _rest_is_washal(rest: str) -> bool:
    """Whether the part after a particle begins with hamzat al-waṣl or the article, judged by the writing:
    - ٱ (explicit) → yes;
    - alif + lam without a vowel, with sukun, or with shaddah → article (وَالْحَمْدُ) → yes;
      alif + VOWELLED lam → long alif of the root (وَالِدِينَا wālidīnā) → no;
    - alif + letter with sukun or shaddah → hamzat al-waṣl (فَاغْفِرْ, بِاسْمِ) → yes;
      alif + vowelled letter → long alif of the root (فَازُوا fāzū) → no.
    An alif not followed by a clear letter → no (stays one word).
    """
    if not rest:
        return False
    if rest[0] == ALIF_WASHAL:
        return True
    # A vowelled bare alif (اِنْ, اَنَّ) is hamzat al-qaṭ‘ written without its sign → the particle is split here
    # too
    if rest[0] == ALIF and len(rest) >= 2 and rest[1] in (FATHAH, KASRAH, DHAMMAH):
        return True
    if rest[0] != ALIF or len(rest) < 2 or not is_arabic(rest[1]):
        return False
    j = 2
    while j < len(rest) and is_harakat(rest[j]):
        j += 1
    marks = rest[2:j]
    if rest[1] == LAM:
        return not marks or SUKUN in marks or SUKUN_UTH in marks or TASYDID in marks
    return bool(marks) and (SUKUN in marks or SUKUN_UTH in marks or TASYDID in marks)


_VOWEL_OF = {FATHAH: 'a', KASRAH: 'i', DHAMMAH: 'u', 'ً': 'a', 'ُ': 'u', 'ٍ': 'i',
             'ࣰ': 'a', 'ࣱ': 'u', 'ࣲ': 'i'}


def _load_daftar(nama: str):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', nama)
    try:
        with open(path, encoding='utf-8') as f:
            entri = json.load(f)['entri']
    except (OSError, ValueError, KeyError):
        return {}
    table = {}
    for e in entri:
        for k in e['kerangka']:
            table.setdefault(k, []).append(e)
    return table


_WAW_AKAR = _load_daftar('waw_roots.json')
_ALIF_LAM_AKAR = _load_daftar('alif_lam_roots.json')


def _letters(word: str) -> list:
    """Word → [(letter, {marks})]; Uthmani marks are unified (ۡ → sukun) and decorative marks dropped."""
    out = []
    for ch in word:
        if ch == SUKUN_UTH:
            ch = SUKUN
        if is_harakat(ch) or ch in _VOWEL_OF:
            if out:
                out[-1][1].add(ch)
        elif 'ء' <= ch <= 'ي' or ch == ALIF_WASHAL:
            out.append((ch, set()))
    return out


def _cocok_daftar(word: str, daftar: dict) -> bool:
    """Whether the letter skeleton is in a closed list and all its vowel and shaddah conditions are met."""
    letters = _letters(word)
    entries = daftar.get(''.join(c for c, _ in letters))
    if not entries:
        return False
    for e in entries:
        ok = True
        for idx, v in e.get('harakat', {}).items():
            marks = letters[int(idx)][1]
            if not any(_VOWEL_OF.get(m) == v for m in marks):
                ok = False; break
        for idx in e.get('tanpa_tasydid', []):
            if idx < len(letters) and TASYDID in letters[idx][1]:
                ok = False
        for idx in e.get('tasydid', []):
            if idx >= len(letters) or TASYDID not in letters[idx][1]:
                ok = False
        if ok:
            return True
    return False


def _is_waw_akar(word: str) -> bool:
    """True if the initial وَ is a root letter according to the closed list (its vowel conditions must be met)."""
    return _cocok_daftar(word, _WAW_AKAR)


def is_alif_lam_akar(word: str) -> bool:
    """True if the initial اَلْ is not the article according to the closed list data/alif_lam_roots.json (اَلْفَ
    alfa).
    """
    return _cocok_daftar(word, _ALIF_LAM_AKAR)

_PARTIKEL_AKAR_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'particle_like_roots.json')
_AKHIRAN = {
    'fiil': ('', 'ت', 'تم', 'تما', 'تن', 'تا', 'نا', 'وا', 'ا', 'ن', 'و', 'ه', 'ها', 'هم', 'هما', 'هن', 'ك', 'كم',
             'كن', 'ني', 'وه', 'وها', 'وهم', 'تموه', 'تموها', 'ته', 'تها', 'تهم', 'تك', 'تكم', 'نه', 'نها', 'ناه',
             'ناها', 'نهم', 'ناهم', 'نك', 'نكم', 'وك', 'وكم'),
    'isim': ('', 'ا', 'ة', 'ت', 'ات', 'ين', 'ون', 'ان', 'ي', 'ه', 'ها', 'هم', 'هما', 'هن', 'ك', 'كم', 'كن', 'نا',
             'ني', 'ته', 'تها', 'تهم', 'تهما', 'تك', 'تكم', 'تنا', 'تي', 'يه', 'يها', 'يهم', 'اه', 'اها', 'اهم', 'اك',
             'اتها', 'اتهم', 'اتك', 'اتكم', 'اتنا', 'اته'),
}


def _load_partikel_akar():
    try:
        with open(_PARTIKEL_AKAR_PATH, encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return {h: v for h, v in data.items() if not h.startswith('_')}


_PARTIKEL_AKAR = _load_partikel_akar()
_NORM_ALIF = str.maketrans({ALIF_HAMZA_ABOVE: ALIF, ALIF_HAMZA_BELOW: ALIF, ALIF_MAD: ALIF, ALIF_WASHAL: ALIF,
                            ALIF_MAQSU: YA})


def _is_partikel_akar(word: str) -> bool:
    """True if the initial بِ/لِ/فَ is a root letter according to the closed list (its vowel conditions must be
    met).
    """
    letters = _letters(word)
    sk = ''.join(c for c, _ in letters).translate(_NORM_ALIF)
    for e in _PARTIKEL_AKAR.get(sk[:1], ()):
        stem = e['kata'].translate(_NORM_ALIF)
        if not sk.startswith(stem) or sk[len(stem):] not in _AKHIRAN[e['jenis']]:
            continue
        if all(int(i) < len(letters) and any(_VOWEL_OF.get(m) == v for m in letters[int(i)][1])
               for i, v in e.get('harakat', {}).items()):
            return True
    return False


def _particle_before_word(s: str, mark_len: int, fused: frozenset = frozenset()) -> bool:
    """Whether the particle بِ/لِ/فَ (s[:mark_len]) before an ORDINARY WORD may be split, judged by the writing and
    the closed list.
    Not if the particle letter carries a dagger alif (فَٰسِقُونَ fāsiqūn), or the rest begins with an unvowelled
    alif (فَاسِق) or with a letter that has a sukun or shaddah (فَضْل, فَضَّلَ: no Arabic word begins with an
    unvowelled letter), is shorter than two letters, is a pronoun suffix (بِهِمْ stays one word), or the word is
    listed in data/particle_like_roots.json.
    """
    if SUPERSCRIPT_ALIF in s[1:mark_len + 1]:
        return False
    rest = s[mark_len:]
    toks = tokenize(rest)
    if not toks:
        return False
    t0 = toks[0]
    i = 1
    while i < len(rest) and is_harakat(rest[i]):
        if rest[i] == TASYDID:
            return False
        i += 1
    if t0['char'] in (ALIF, ALIF_MAD, ALIF_MAQSU) or not t0['harakat'] \
            or t0['harakat'][0] in (SUKUN, SUKUN_UTH):
        return False
    bare = ''.join(c for c in strip_harakat(rest) if is_arabic(c) or c in (ALIF_MAQSU, TA_MARBU)).translate(_NORM_ALIF)
    if len(bare) < 2 or bare in ('له', 'لله'):
        return False                                # لِلَّهِ: the divine name has its own path
    if s[0] != 'ف' and bare in fused:
        return False                                # bi/li + function words that stay joined (BaAlwi: limā, liman, bimā)
    if s[0] != 'ف' and (bare in DHAMIR_SUFFIX or bare in ('هو', 'هي')):
        return False                                # بِهِمْ, لَهُمْ are one word; فَهُمْ = fa + hum
    return not _is_partikel_akar(s)


def presplit_word(word: str, split: frozenset = frozenset(), fused: frozenset = frozenset()) -> list[tuple]:
    """Separate particles (wa, fa, fī, bi, li) attached to the front of a word.
    split: the particles bi/li/fa that are also split before an ORDINARY WORD (the PARTICLE_SPLIT switch);
    without it they are split only before hamzat al-waṣl or the article, لا, hamzah, and the divine name.

    Returns a list of (text, tag), where tag is:
        'word'          → ordinary word
        'partikel_wa'   → وَ
        'partikel_fa'   → فَ
        'partikel_fī'   → فِي
        'partikel_bi'   → بِ
        'partikel_li'   → لِ
    """
    result = []
    s = word

    while s:
        # ----------------------------------------------------------------
        # وَ — waw with fatḥah
        # ----------------------------------------------------------------
        if len(s) > 3 and s[0] == WAW and s[1] == TASYDID and s[2] == FATHAH and not result:
            s = s[0] + s[2:]
        if len(s) > 2 and s[0] == WAW and s[1] == FATHAH:
            rest = s[2:]
            # Do not split if و is a root letter according to the closed list (وَلَدٌ walad, وَجَدَ wajada)
            if _is_waw_akar(s):
                result.append((s, 'word')); break
            # Do not split if the next letter has a shaddah (verb)
            if _rest_starts_tasydid(rest):
                result.append((s, 'word')); break
            # Do not split if the rest begins with consonant + sukun (e.g. وَقْتٌ)
            if len(rest) >= 2 and is_arabic(rest[0]) and rest[1] in (SUKUN, SUKUN_UTH):
                result.append((s, 'word')); break
            # Do not split if the waw carries a dagger alif — wā belongs to the root (وَٰعَدۡنَا wā‘adnā)
            if rest[0] == SUPERSCRIPT_ALIF:
                result.append((s, 'word')); break
            # Do not split if the rest begins with an unvowelled alif not followed by lam: it may be a long alif
            # of the root (وَاحِد wāḥid, وَاسِع wāsi‘). EXCEPTION: the letter after the alif has a sukun or
            # shaddah. An alif before an unvowelled letter cannot be a long vowel, so it is hamzat al-waṣl
            # (وَابْنُ wabnu, وَاجْعَلْ waj‘al, وَاتَّقُوا wattaqū). This is decided by the writing, not guessed.
            # A vowelled alif may be split (wa + iyyāka).
            _rest_alif_has_vowel = (len(rest) >= 2 and
                                    rest[1] in (FATHAH, KASRAH, DHAMMAH, SUKUN, TASYDID))
            _rest_alif_washal = (len(rest) >= 3 and rest[0] == ALIF and is_arabic(rest[1])
                                 and rest[2] in (SUKUN, SUKUN_UTH, TASYDID))
            if (len(rest) >= 3 and rest[0] == ALIF
                    and rest[1] != LAM
                    and not _rest_alif_has_vowel
                    and not _rest_alif_washal):
                result.append((s, 'word')); break
            if len(rest) >= 3 and rest[0] == ALIF and rest[1] == LAM and not _rest_is_washal(rest):
                result.append((s, 'word')); break
            result.append((s[:2], 'partikel_wa'))
            s = rest
            continue

        # ----------------------------------------------------------------
        # Unvowelled و + a hamzat al-waṣl shown by the writing (sukun or shaddah after the alif or lam): واجْعَلْ,
        # والْحَمْد → wa + … . Fully unvocalised words (والد) are not split: ambiguous.
        # ----------------------------------------------------------------
        if (len(s) > 3 and s[0] == WAW and s[1] == ALIF and _rest_is_washal(s[1:])
                and any(m in s[2:6] for m in (SUKUN, SUKUN_UTH, TASYDID))):
            result.append((WAW + FATHAH, 'partikel_wa'))
            s = s[1:]
            continue

        # ----------------------------------------------------------------
        # فَ — fa with fatḥah
        # ----------------------------------------------------------------
        if len(s) > 2 and s[0] == '\u0641' and s[1] == FATHAH:
            rest = s[2:]
            if _rest_starts_tasydid(rest):
                result.append((s, 'word')); break
            bare_rest        = strip_harakat(rest)
            starts_alwashal  = _rest_is_washal(rest)
            starts_la        = bare_rest in ('لا', 'لآ')
            starts_hamza_qta = (rest and rest[0] in (ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW, ALIF_MAD, HAMZA)  # also آ/ء (فَآمَنَ fa āmana)
                                and not (len(rest) > 1 and rest[1] in (SUKUN, SUKUN_UTH)))  # an unvowelled hamzah does not begin a word: فَأْتُوا fa’tū
            # الله / لله
            starts_jalalah   = ((len(bare_rest) >= 4 and bare_rest.startswith('الله'))
                                or (len(bare_rest) >= 3 and bare_rest.startswith('لله')))
            starts_lil       = False
            if len(rest) >= 3 and rest[0] == LAM and rest[1] == KASRAH and rest[2] == LAM:
                if len(rest) > 3 and rest[3] == SUKUN:
                    starts_lil = True
                elif (len(rest) > 4 and rest[3] in SYAMSIYAH
                      and (rest[4] == TASYDID or (len(rest) > 5 and rest[5] == TASYDID))):
                    starts_lil = True
            if not (starts_alwashal or starts_la or starts_hamza_qta
                    or starts_jalalah or starts_lil
                    or ('fa' in split and not result and _particle_before_word(s, 2))):
                result.append((s, 'word')); break
            result.append((s[:2], 'partikel_fa'))
            s = rest
            continue

        # ----------------------------------------------------------------
        # فِي — the particle fī
        # ----------------------------------------------------------------
        # (a yā’ with a vowel or shaddah belongs to the word itself: فِيَّ fiyya)
        if (len(s) > 3 and s[0] == '\u0641' and s[1] == KASRAH and s[2] == YA
                and s[3] not in (TASYDID, FATHAH, KASRAH, DHAMMAH)):
            skip = 3                                  # marks after ي (ْ, maddah ٓ فِيٓ) belong to the particle
            while skip < len(s) and is_harakat(s[skip]):
                skip += 1
            rest = s[skip:]
            bare_rest = strip_harakat(rest)
            # Do not split if the rest is a short pronoun suffix
            if bare_rest in DHAMIR_SUFFIX or (bare_rest and bare_rest[0] == 'ه'):
                pass  # keep as one word
            else:
                result.append((s[:skip], 'partikel_fī'))
                s = rest
                continue

        # ----------------------------------------------------------------
        # كَ — ONLY before the article al- (كَالْحَاجِبِ, كَالَّذِي). The lam of the article is unvowelled, has a
        # sukun, or is followed by a sun letter with shaddah; كَالَ (kāla, vowelled lam) stays one word.
        # ----------------------------------------------------------------
        if (len(s) > 4 and s[0] == KAF and s[1] == FATHAH
                and s[2] in (ALIF, ALIF_WASHAL) and s[3] == LAM):
            j = 4
            while j < len(s) and is_harakat(s[j]):
                j += 1
            lam_marks = s[4:j]
            if (not lam_marks or SUKUN in lam_marks or SUKUN_UTH in lam_marks
                    or TASYDID in lam_marks):
                result.append((s[:2], 'partikel_ka'))
                s = s[2:]
                continue

        # ----------------------------------------------------------------
        # بِ — ba with kasrah
        # ----------------------------------------------------------------
        if len(s) > 2 and s[0] == BA and s[1] == KASRAH:
            rest = s[2:]
            bare_rest       = strip_harakat(rest)
            starts_alwashal = _rest_is_washal(rest)
            starts_la       = bare_rest in ('لا', 'لآ')
            starts_hamza_qta = (rest and rest[0] in (ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW, ALIF_MAD, HAMZA)  # also آ/ء (فَآمَنَ fa āmana)
                                and not (len(rest) > 1 and rest[1] in (SUKUN, SUKUN_UTH)))  # an unvowelled hamzah does not begin a word: فَأْتُوا fa’tū
            starts_jalalah  = len(bare_rest) >= 4 and bare_rest.startswith('الله')
            if not (starts_alwashal or starts_la or starts_hamza_qta or starts_jalalah
                    or ('bi' in split and _particle_before_word(s, 2, fused))):
                result.append((s, 'word')); break
            result.append((s[:2], 'partikel_bi'))
            s = rest
            continue

        # ----------------------------------------------------------------
        # لِلْ / لِل — li + al. Insert a virtual hamzat al-waṣl so that it is handled as al-. The ALIF_WASHAL
        # guard keeps the rule from matching again on the next pass (s = لِٱل...); without it the alif would be
        # inserted twice (لِلنَّاسِ → ٱٱلنَّاسِ) and the article would not be recognised.
        # ----------------------------------------------------------------
        # (emphatic لَ + al: لَلدَّارُ lad-dāru — no base word begins with لَلْ)
        if (s.startswith(LAM) and (KASRAH in s[1:3] or FATHAH in s[1:3]) and LAM in s[1:4]
                and ALIF_WASHAL not in s[1:3]):
            rest_lil = s[s.find(LAM, 1) + 1:]
            if rest_lil and rest_lil[0] in (SUKUN, SUKUN_UTH):   # also the Uthmani sukun ۡ (لِلۡمُتَّقِينَ)
                split_idx = s.find(LAM, 1)
                s = s[:split_idx] + ALIF_WASHAL + s[split_idx:]
                continue
            elif (len(rest_lil) >= 2 and rest_lil[0] in SYAMSIYAH
                  and (rest_lil[1] == TASYDID
                       or (len(rest_lil) > 2 and rest_lil[2] == TASYDID))):
                split_idx = s.find(LAM, 1)
                s = s[:split_idx] + ALIF_WASHAL + s[split_idx:]
                continue
            # The lam of the article has its own shaddah; this is not the divine name لِلَّهِ
            elif (rest_lil and TASYDID in rest_lil[:2]
                  and not strip_harakat(s).startswith('لله')):
                split_idx = s.find(LAM, 1)
                s = s[:split_idx] + ALIF_WASHAL + s[split_idx:]
                continue

        # ----------------------------------------------------------------
        # لَ + hamzat al-waṣl written ا (Indonesian Qur'an, ordinary typing): لَاسْتَكْثَرْتُ = لَٱسۡتَكۡثَرۡتُ →
        # la + istaktsartu. An alif followed by an unvowelled letter is not a long vowel.
        # ----------------------------------------------------------------
        if _LA_WASHAL.match(s):
            s = s[:2] + ALIF_WASHAL + s[3:]

        # ----------------------------------------------------------------
        # emphatic لَ + al (alif already inserted above): لَلدَّارُ → la + ٱلدَّارُ
        # ----------------------------------------------------------------
        if len(s) > 3 and s[0] == LAM and s[1] == FATHAH and s[2] == ALIF_WASHAL:
            result.append((s[:2], 'partikel_la'))
            s = s[2:]
            continue

        # ----------------------------------------------------------------
        # لِ — lam with kasrah. لِّ with shaddah (marks idghām across words in the Qur'an, e.g. هُدًى
        # لِّلْمُتَّقِيْنَ) is treated the same; the shaddah goes with the particle.
        # ----------------------------------------------------------------
        if s.startswith(LAM) and KASRAH in s[1:3]:
            _li_idx = 2 if s[1] == KASRAH else 3
            if len(s) > _li_idx and s[_li_idx] == TASYDID:
                _li_idx += 1
            rest = s[_li_idx:]
            bare_rest       = strip_harakat(rest)
            starts_alwashal = _rest_is_washal(rest)
            starts_la       = bare_rest in ('لا', 'لآ')
            starts_hamza_qta = (rest and rest[0] in (ALIF_HAMZA_ABOVE, ALIF_HAMZA_BELOW, ALIF_MAD, HAMZA)  # also آ/ء (فَآمَنَ fa āmana)
                                and not (len(rest) > 1 and rest[1] in (SUKUN, SUKUN_UTH)))  # an unvowelled hamzah does not begin a word: فَأْتُوا fa’tū
            starts_jal_li   = len(bare_rest) >= 3 and bare_rest.startswith('لله')
            if not (starts_alwashal or starts_la or starts_hamza_qta or starts_jal_li
                    or ('li' in split and _particle_before_word(s, _li_idx, fused))):
                result.append((s, 'word')); break
            result.append((s[:_li_idx], 'partikel_li'))
            s = rest
            continue

        # No particle matches — an ordinary word
        result.append((s, 'word'))
        break

    return result or [(word, 'word')]


def presplit_text(text: str, split: frozenset = frozenset(), fused: frozenset = frozenset()) -> list[tuple]:
    """Split text into segments (text, tag).

    Tags:
        'space'         → whitespace
        'other'         → non-Arabic
        'word'          → ordinary Arabic word
        'partikel_*'    → separated particle
    """
    parts = re.split(r'(\s+)', text)
    result = []
    for p in parts:
        if not p:
            continue
        if p.isspace():
            result.append((p, 'space'))
            continue
        # Check for Arabic characters
        if not any(is_arabic(c) or c in (TA_MARBU, ALIF_MAQSU, ALIF_MAD) for c in p):
            # Arabic marks without a letter (leftovers, stray marks from the U+08D3–08FF block) are not carried
            # into the Latin output
            p = ''.join(c for c in p if not is_harakat(c))
            if p:
                result.append((p, 'other'))
            continue
        result.extend(presplit_word(p, split, fused))
    return result
