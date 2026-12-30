# arabic-transliterator

Rule-based Arabic–Latin transliteration in eight systems. This is the engine behind [translit.maktaba.ws](https://translit.maktaba.ws).

- Pure Python, no dependencies, works offline.
- The same text always gives the same result.
- Every system follows a published [system profile](https://github.com/baalwi-heritage/transliteration-references).

> **Please check the results.** This is a tool to assist transliteration, not a final or authoritative text. Always have the
> output reviewed before publishing it, especially for the Qur'an, hadith, and supplications. See [Accuracy](#accuracy).

## Systems

| Id | System | Basmalah | Profile |
|---|---|---|---|
| `baalwi-en` | BaAlwi English | Bismillāhir raḥmānir raḥīm | [English](https://doi.org/10.5281/zenodo.25664592) |
| `baalwi-id` | BaAlwi Indonesia | Bismillāhir raḥmānir raḥīm | [Indonesian](https://doi.org/10.5281/zenodo.25664595) |
| `alalc` | ALA-LC (2012) | Bismillāhi al-raḥmāni al-raḥīm | [English](https://doi.org/10.5281/zenodo.25651220) |
| `ijmes` | IJMES | Bismillāhi al-raḥmāni al-raḥīm | [English](https://doi.org/10.5281/zenodo.25651794) |
| `dmg` | DMG (2025 supplement) | Bi-smi llāhi r-raḥmāni r-raḥīm | [English](https://doi.org/10.5281/zenodo.25660116) |
| `lpmq` | Kemenag RI-LPMQ | Bismillāhir-raḥmānir-raḥīm(i) | [English](https://doi.org/10.5281/zenodo.25647796) |
| `nahdliyyin` | Nahdliyyin | Bismillâhir-raḫmânir-raḫîm | [English](https://doi.org/10.5281/zenodo.25649047) |
| `aaoo` | AA/OO (Indonesian) | Bismillaahir rohmaanir rohiim | [English](https://doi.org/10.5281/zenodo.25661393) |

## Installation

Python 3.11 or newer.

```
pip install arabic-transliterator
```

## Use

In Python:

```python
from arabic_transliterator import transliterate

transliterate('اَلْحَمْدُ لِلّٰهِ رَبِّ الْعٰلَمِيْنَ', 'lpmq')
# 'Al-ḥamdu lillāhi rabbil-‘ālamīn(a)'
```

From the command line, for a UTF-8 text file:

```
arabic-transliterator --system lpmq input.txt --output output.txt
arabic-transliterator --list
```

## The text must be vocalised

The engine reads what is written; it does not guess vowels. Text without ḥarakāt gives consonants only (أحمد becomes `’Ḥmd`).

## Accuracy

In a test on the complete Qur'an (6,236 verses), about 95% of the words in `lpmq` and 98% in `nahdliyyin` were identical to a published
Latin text in the same system. The other systems are tested on examples. These figures do not replace checking the results.

Known limits are listed in [docs/limitations.md](https://github.com/baalwi-heritage/arabic-transliterator/blob/main/docs/limitations.md).

## Tests

```
python -m unittest discover -s tests
```

A new system needs only a letter table and a set of switches: see [docs/adding-a-system.md](https://github.com/baalwi-heritage/arabic-transliterator/blob/main/docs/adding-a-system.md).

## Licence

[MIT](https://github.com/baalwi-heritage/arabic-transliterator/blob/main/LICENSE). You may use, change, and redistribute this engine, including in commercial and closed-source software, as long as the
copyright and licence notice is kept. Waqf 2026 by Ba Alawi Masters Heritage Trust.

## Citation

To cite this software, use [doi.org/10.5281/zenodo.25784842](https://doi.org/10.5281/zenodo.25784842).

## Feedback

Corrections are welcome at **info@baalwi.net** or through an [issue](https://github.com/baalwi-heritage/arabic-transliterator/issues). Please include the Arabic text, the system, the
result, and the expected form with its source.
