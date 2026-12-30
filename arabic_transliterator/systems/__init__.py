"""The available systems. To add one, import its class and list it in REGISTRY."""
from __future__ import annotations

from arabic_transliterator.systems.aaoo import IndonesianAAOO
from arabic_transliterator.systems.alalc import EnglishALALC
from arabic_transliterator.systems.baalwi import IndonesianBaAlwi
from arabic_transliterator.systems.dmg import GermanDMG
from arabic_transliterator.systems.english import EnglishBaAlwi
from arabic_transliterator.systems.ijmes import EnglishIJMES
from arabic_transliterator.systems.lpmq import IndonesianLPMQ
from arabic_transliterator.systems.nahdliyyin import IndonesianNahdliyyin

REGISTRY = {
    'baalwi-en': EnglishBaAlwi(),
    'baalwi-id': IndonesianBaAlwi(),
    'alalc': EnglishALALC(),
    'ijmes': EnglishIJMES(),
    'dmg': GermanDMG(),
    'lpmq': IndonesianLPMQ(),
    'nahdliyyin': IndonesianNahdliyyin(),
    'aaoo': IndonesianAAOO(),
}

NAMES = {
    'baalwi-en': 'BaAlwi English',
    'baalwi-id': 'BaAlwi Indonesia',
    'alalc': 'ALA-LC',
    'ijmes': 'IJMES',
    'dmg': 'DMG',
    'lpmq': 'Kemenag RI-LPMQ',
    'nahdliyyin': 'Nahdliyyin',
    'aaoo': 'AA/OO (Indonesian)',
}

for _id, _system in REGISTRY.items():
    _system.system_id = _id


def get_system(system: str):
    """Return the system object for an id such as 'lpmq'."""
    try:
        return REGISTRY[system]
    except KeyError:
        raise ValueError(f"Unknown system {system!r}. Available: {', '.join(REGISTRY)}") from None


def list_systems() -> dict[str, str]:
    """Return {id: display name}."""
    return {sid: NAMES.get(sid, s.display_name) for sid, s in REGISTRY.items()}


def transliterate(text: str, system: str) -> str:
    """Transliterate vocalised Arabic text. Line breaks and non-Arabic text are kept."""
    return get_system(system).transliterate(text)
