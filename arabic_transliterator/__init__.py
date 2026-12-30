"""Rule-based Arabic–Latin transliteration in eight systems.

>>> from arabic_transliterator import transliterate
>>> transliterate('بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ', 'nahdliyyin')
'Bismillâhir-raḫmânir-raḫîm'
"""
from arabic_transliterator.systems import get_system, list_systems, transliterate

__version__ = '1.0.0'
__all__ = ['transliterate', 'list_systems', 'get_system', '__version__']
