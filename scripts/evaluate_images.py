"""CLIP vs pixels: transformed crop retrieval, explicitly not supplier matching."""
import json
from pathlib import Path
from PIL import Image, ImageEnhance
from catalog_intel.core import sha256
from catalog_intel.images import pixel_embedding

ROOT=Path(__file__).resolve().parents[1]
MODEL='openai/clip-vit-base-patch32'
REVISION='3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268'


def load_gallery(crops):
    if not crops:
        raise ValueError("Prepare benchmark crops before scoring retrieval")
    gallery = []
    for crop in crops:
        path = Path(crop["path"])
        if sha256(path) != crop["image_sha256"]:
            raise ValueError(f"Benchmark crop changed: {crop['id']}")
        with Image.open(path) as image:
            gallery.append(image.convert("RGB"))
    return gallery


def run():
    import numpy as np
    import torch
    from transformers import CLIPModel, CLIPProcessor
    crops=json.loads((ROOT/'private/benchmark/crops.json').read_text())
    gallery=load_gallery(crops)
    queries=[ImageEnhance.Contrast(im.resize((max(1,im.width//2),max(1,im.height//2)))).enhance(0.75) for im in gallery]
    processor=CLIPProcessor.from_pretrained(MODEL,revision=REVISION,use_fast=False)
    model=CLIPModel.from_pretrained(MODEL,revision=REVISION).eval()
    with torch.inference_mode():
        vectors=model.get_image_features(**processor(images=gallery+queries,return_tensors='pt'))
        vectors=vectors/vectors.norm(dim=-1,keepdim=True)
    n=len(gallery)
    learned=(vectors[n:]@vectors[:n].T).numpy()
    baseline=np.array([pixel_embedding(im) for im in queries]) @ np.array([pixel_embedding(im) for im in gallery]).T
    def score(matrix):
        ranks=np.argsort(-matrix,axis=1,kind='stable')
        return dict(recall_at_1=float(np.mean(ranks[:,0]==np.arange(n))),
                    recall_at_3=float(np.mean([i in row[:3] for i,row in enumerate(ranks)])),
                    rankings=[[crops[j]['id'] for j in row] for row in ranks])
    return dict(model=MODEL,revision=model.config._commit_hash,split='dev',queries=n,gallery=n,baseline=score(baseline),learned=score(learned),
                protocol='Each query is a half-resolution, 0.75-contrast version of its own real catalogue crop, with three other chairs as distractors.',
                decision='Not enabled in production: augmentation retrieval cannot establish cross-supplier equivalence or generalization.',
                limitations='No independent-view positives or held-out image pairs. Scores are retrieval smoke tests only.')


if __name__=='__main__':
    (ROOT/'benchmarks/image-retrieval.json').write_text(json.dumps(run(),indent=2),encoding='utf-8')
