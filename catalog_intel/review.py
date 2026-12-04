"""Optimistic, auditable corrections without overwriting original evidence."""
import copy
import hashlib
import json
from datetime import datetime
from .core import FIELDS, record


def product_id(product, source_hash):
    identity=dict(supplier=product['supplier'],source_sha256=source_hash,raw=product['raw'],evidence=product['evidence'])
    return hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:24]


def apply_corrections(products, corrections):
    if not isinstance(corrections, list):
        raise ValueError("Corrections must be a list of records")
    output=copy.deepcopy(products)
    index={p['id']:p for p in output}
    if len(index)!=len(output):
        raise ValueError('Ambiguous product IDs')
    for correction in corrections:
        if not isinstance(correction, dict):
            raise ValueError('Each correction must be a record')
        for key in ('product_id','field','old','new','reviewer','reason','timestamp'):
            if key not in correction:
                raise ValueError(f'Missing correction {key}')
            if not isinstance(correction[key], str):
                raise ValueError(f'Correction {key} must be text')
        if not correction['reviewer'].strip() or not correction['reason'].strip():
            raise ValueError('Reviewer and reason are required')
        if datetime.fromisoformat(correction['timestamp']).tzinfo is None:
            raise ValueError('Correction timestamp must include timezone')
        field=correction['field']
        if field not in FIELDS or correction['product_id'] not in index:
            raise ValueError('Unknown field or product')
        product=index[correction['product_id']]
        if product['raw'][field]!=correction['old']:
            raise ValueError('Stale correction or non-string replacement')
        if 'original' not in product:
            product['original'] = copy.deepcopy({k: product[k] for k in ('raw', 'evidence', 'normalized', 'issues')})
        product.setdefault('audit',[]).append(copy.deepcopy(correction))
        values={**product['raw'],field:correction['new']}
        evidence = product['evidence'].copy()
        original=evidence.get(field)
        evidence[field]=dict(method='human correction',reviewer=correction['reviewer'],reason=correction['reason'],
                             timestamp=correction['timestamp'],original=original)
        rebuilt=record(product['supplier'],'',values,{},'human correction')
        if rebuilt is None:
            raise ValueError('Correction removes product identity')
        image_issue = 'image reference missing or outside project' in product['issues']
        product.update(raw=rebuilt['raw'],normalized=rebuilt['normalized'],issues=rebuilt['issues'],evidence=evidence)
        if field == 'image':
            product.pop('image_sha256',None)
        elif image_issue:
            product['issues'].append('image reference missing or outside project')
    return output
