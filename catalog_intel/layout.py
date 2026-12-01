"""PDF table baseline and inspectable page geometry; no learned default."""
from .core import header_keys, norm_key, record


def pdf_tables(page, rel, supplier):
    words = page.get_text('words', sort=True)
    for table in page.find_tables().tables:
        # Keep complete PDF words: some table engines detach decimal points
        # from prices while reordering individual glyphs inside a cell.
        rows = []
        for row in table.rows:
            values = []
            for cell in row.cells:
                selected = [w for w in words if cell and cell[0] <= (w[0]+w[2])/2 < cell[2]
                            and cell[1] <= (w[1]+w[3])/2 < cell[3]]
                values.append(' '.join(w[4] for w in selected))
            rows.append(values)
        if not rows:
            continue
        keys = [norm_key(value) for value in rows[0]]
        if not ({"sku", "name"} & set(keys)):
            continue
        keys = header_keys(rows[0])
        for row_index, values in enumerate(rows[1:], 1):
            locations = {key: f"page {page.number+1}, table {tuple(table.bbox)}, row {row_index+1}, column {i+1}"
                         for i,key in enumerate(keys)}
            product = record(supplier, rel, dict(zip(keys,values)), locations, "pdf table")
            if product:
                yield product


def page_geometry(page):
    return dict(page=page.number+1,width=page.rect.width,height=page.rect.height,
                blocks=[dict(bbox=list(block[:4]),text=block[4]) for block in page.get_text("blocks") if block[6]==0],
                images=[dict(bbox=list(item["bbox"]),number=item["number"]) for item in page.get_image_info()])


def visual_regions(image):
    """Connected ink baseline for scanned product cards (pixel coordinates)."""
    import cv2
    import numpy as np
    gray = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2GRAY)
    mask = cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,51,15)
    mask = cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((25,25),np.uint8))
    contours,_ = cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    boxes=[]
    for contour in contours:
        x,y,w,h=cv2.boundingRect(contour)
        if 0.015*image.width*image.height < w*h < 0.8*image.width*image.height:
            boxes.append([x,y,x+w,y+h])
    return sorted(boxes)
