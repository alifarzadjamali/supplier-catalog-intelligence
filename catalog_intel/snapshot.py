"""Compare two extracted product snapshots by supplier and SKU."""
from .core import FIELDS


def index_products(products):
    """Index products only when supplier and SKU form an unambiguous key."""
    index = {}
    for product in products:
        key = (product['supplier'], product['raw']['sku'])
        if not all(key):
            raise ValueError('Every product needs a supplier and SKU for snapshot comparison')
        if key in index:
            raise ValueError(f'Duplicate supplier and SKU: {key!r}')
        index[key] = product
    return index


def compare_snapshots(before, after):
    old, new = index_products(before), index_products(after)
    added = [dict(supplier=supplier, sku=sku) for supplier, sku in sorted(new.keys() - old.keys())]
    removed = [dict(supplier=supplier, sku=sku) for supplier, sku in sorted(old.keys() - new.keys())]
    changed = []
    for supplier, sku in sorted(old.keys() & new.keys()):
        key = (supplier, sku)
        fields = {field: {'before': old[key]['raw'][field], 'after': new[key]['raw'][field]}
                  for field in FIELDS if old[key]['raw'][field] != new[key]['raw'][field]}
        if fields:
            changed.append(dict(supplier=supplier, sku=sku, fields=fields))
    return dict(added=added, removed=removed, changed=changed)
