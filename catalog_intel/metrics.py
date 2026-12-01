"""Small deterministic metrics; empty denominators are unknown, not perfect."""
import math
import re
import unicodedata


def tokens(value):
    return re.findall(r"\w+|[^\w\s]", unicodedata.normalize("NFKC", value).casefold())


def edit_distance(a, b):
    if len(b) > len(a):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        current = [i]
        for j, right in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j-1] + (left != right)))
        previous = current
    return previous[-1]


def error_rate(reference, prediction, characters=False):
    a, b = (list(reference), list(prediction)) if characters else (tokens(reference), tokens(prediction))
    errors = edit_distance(a, b)
    return dict(errors=errors, reference_units=len(a), rate=errors / len(a) if a else None)


def precision_recall(tp, fp, fn):
    return dict(tp=tp, fp=fp, fn=fn, precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None, f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None)


def validate_box(box):
    if (len(box) != 4 or any(not math.isfinite(v) for v in box)
            or box[0] >= box[2] or box[1] >= box[3]):
        raise ValueError("Region boxes require finite coordinates and positive area")


def iou(a, b):
    validate_box(a)
    validate_box(b)
    intersection = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    union = (a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersection
    return intersection/union if union > 0 else 0


def regions(expected, predicted, threshold=0.5):
    if not math.isfinite(threshold) or not 0 < threshold <= 1:
        raise ValueError("Region threshold must be greater than zero and at most one")
    for box in (*expected, *predicted):
        validate_box(box)
    candidates = sorted(((iou(a,b), i,j) for i,a in enumerate(expected) for j,b in enumerate(predicted)), reverse=True)
    used_a, used_b = set(), set()
    for score, i, j in candidates:
        if score >= threshold and i not in used_a and j not in used_b:
            used_a.add(i); used_b.add(j)
    return precision_recall(len(used_a), len(predicted)-len(used_b), len(expected)-len(used_a))
