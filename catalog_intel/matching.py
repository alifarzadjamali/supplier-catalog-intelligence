"""Specification gates apply before any image candidate may be suggested."""
from .core import decimal, match_value, text

SPEC_FIELDS=('category','material','finish','dimensions','variant','pack_size')


def specification_key(raw):
    if any(not text(raw.get(field)) for field in SPEC_FIELDS):
        return None
    pack=decimal(raw['pack_size'])
    if pack is None or pack <= 0 or pack != int(pack):
        return None
    return tuple(str(int(pack)) if field=='pack_size' else match_value(field,raw[field]) for field in SPEC_FIELDS)


def compatibility(left, right):
    a,b=specification_key(left),specification_key(right)
    if a is None or b is None:
        return 'insufficient evidence'
    return 'compatible' if a==b else 'incompatible'


def gate_candidates(query, candidates):
    key = specification_key(query)
    if key is None:
        return []
    return [candidate for candidate in candidates if specification_key(candidate["raw"]) == key]
