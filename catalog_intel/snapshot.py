"""Compare two extracted product snapshots by supplier and SKU."""
from .core import FIELDS


def index_products(products):
    """Index products only when supplier and SKU form an unambiguous key."""
    if not isinstance(products, list):
        raise ValueError('Snapshot must be a list of products')
    index, unkeyed = {}, []
    for position, product in enumerate(products, 1):
        if not isinstance(product, dict) or not isinstance(product.get('supplier'), str):
            raise ValueError(f'Product {position} needs a supplier')
        raw = product.get('raw')
        if not isinstance(raw, dict) or any(not isinstance(raw.get(field), str) for field in FIELDS):
            raise ValueError(f'Product {position} needs text values for all raw fields')
        key = (product['supplier'], raw['sku'])
        if not all(value.strip() for value in key):
            unkeyed.append(dict(position=position, supplier=key[0], sku=key[1], product_id=product.get('id')))
            continue
        if key in index:
            raise ValueError(f'Duplicate supplier and SKU: {key!r}')
        index[key] = product
    return index, unkeyed


def compare_snapshots(before, after):
    old, unkeyed_before = index_products(before)
    new, unkeyed_after = index_products(after)
    added = [dict(supplier=supplier, sku=sku, product_id=new[(supplier, sku)].get('id'))
             for supplier, sku in sorted(new.keys() - old.keys())]
    removed = [dict(supplier=supplier, sku=sku, product_id=old[(supplier, sku)].get('id'))
               for supplier, sku in sorted(old.keys() - new.keys())]
    changed = []
    for supplier, sku in sorted(old.keys() & new.keys()):
        key = (supplier, sku)
        fields = {field: {'before': old[key]['raw'][field], 'after': new[key]['raw'][field],
                          'before_evidence': old[key].get('evidence', {}).get(field),
                          'after_evidence': new[key].get('evidence', {}).get(field)}
                  for field in FIELDS if old[key]['raw'][field] != new[key]['raw'][field]}
        if fields:
            changed.append(dict(supplier=supplier, sku=sku, before_id=old[key].get('id'),
                                after_id=new[key].get('id'), fields=fields))
    return dict(added=added, removed=removed, changed=changed,
                unkeyed_before=unkeyed_before, unkeyed_after=unkeyed_after)
