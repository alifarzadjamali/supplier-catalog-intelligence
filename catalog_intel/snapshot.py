"""Compare two extracted product snapshots by supplier and SKU."""
from .core import FIELDS, MONEY, decimal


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
            change = dict(supplier=supplier, sku=sku, before_id=old[key].get('id'),
                          after_id=new[key].get('id'), fields=fields)
            a, b = old[key]['raw'], new[key]['raw']
            old_price, new_price = decimal(a['unit_price']), decimal(b['unit_price'])
            if (old_price is not None and new_price is not None and old_price >= 0 and new_price >= 0
                    and a['currency'] in MONEY and a['currency'] == b['currency']
                    and decimal(a['pack_size']) is not None and decimal(a['pack_size']) > 0
                    and decimal(a['pack_size']) == int(decimal(a['pack_size']))
                    and decimal(a['pack_size']) == decimal(b['pack_size'])
                    and old_price != new_price):
                change['price_delta_per_pack'] = str(new_price - old_price)
            changed.append(change)
    return dict(added=added, removed=removed, changed=changed,
                unkeyed_before=unkeyed_before, unkeyed_after=unkeyed_after,
                counts=dict(before=len(before), after=len(after), added=len(added),
                            removed=len(removed), changed=len(changed),
                            unchanged=len(old.keys() & new.keys()) - len(changed),
                            unkeyed_before=len(unkeyed_before), unkeyed_after=len(unkeyed_after)))


def render_text(report):
    """Render a compact review summary with JSON-escaped supplier values."""
    import json
    quote = lambda value: json.dumps(value, ensure_ascii=False)
    counts = report['counts']
    lines = [f"Products: {counts['before']} before, {counts['after']} after",
             f"Added: {counts['added']}; removed: {counts['removed']}; changed: {counts['changed']}; unchanged: {counts['unchanged']}",
             f"Unkeyed: {counts['unkeyed_before']} before, {counts['unkeyed_after']} after"]
    for label in ('added', 'removed'):
        for item in report[label]:
            lines.append(f"{label.title()}: {quote(item['supplier'])} / {quote(item['sku'])}")
    for item in report['changed']:
        lines.append(f"Changed: {quote(item['supplier'])} / {quote(item['sku'])}")
        for field, change in item['fields'].items():
            lines.append(f"  {field}: {quote(change['before'])} -> {quote(change['after'])}")
    return '\n'.join(lines) + '\n'
