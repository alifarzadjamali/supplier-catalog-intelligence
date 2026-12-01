"""Page image provenance and conservative geometry-based link suggestions."""
import math
from pathlib import Path


def suggest_link(image_box, captions, max_gap=80):
    scores=[]
    for caption in captions:
        box=caption['bbox']
        overlap=max(0,min(image_box[2],box[2])-max(image_box[0],box[0]))
        gap=box[1]-image_box[3]
        if overlap and -10 <= gap <= max_gap:
            scores.append((abs(gap),caption['id']))
    scores.sort()
    if not scores or (len(scores)>1 and scores[1][0]-scores[0][0]<10):
        return None
    return dict(product_id=scores[0][1],method='nearest caption below image',status='candidate')


def crop_page(pdf_path, page_number, bbox, scale, output):
    import pymupdf
    from PIL import Image
    from .core import sha256
    from .metrics import validate_box
    validate_box(bbox)
    if not math.isfinite(scale) or scale <= 0 or bbox[0] < 0 or bbox[1] < 0:
        raise ValueError('Invalid crop geometry')
    output = Path(output)
    if output.resolve() == Path(pdf_path).resolve() or (
        output.exists() and output.samefile(pdf_path)
    ):
        raise ValueError('Crop output must differ from the source PDF')
    with pymupdf.open(pdf_path) as pdf:
        if not 1 <= page_number <= len(pdf):
            raise ValueError('Invalid page')
        pix=pdf[page_number-1].get_pixmap(matrix=pymupdf.Matrix(scale,scale))
        if bbox[2]>pix.width or bbox[3]>pix.height:
            raise ValueError('Crop is outside page')
        image=Image.frombytes('RGB',(pix.width,pix.height),pix.samples).crop(bbox)
        output.parent.mkdir(parents=True,exist_ok=True)
        image.save(output)
    return dict(source_sha256=sha256(pdf_path),page=page_number,bbox=bbox,render_scale=scale,
                image_sha256=sha256(output),path=str(output),status='candidate')


def pixel_embedding(image):
    import numpy as np
    vector=np.asarray(image.convert('L').resize((32,32)),dtype=float).reshape(-1)
    vector-=vector.mean()
    norm=float(np.linalg.norm(vector))
    return vector/norm if norm else vector
