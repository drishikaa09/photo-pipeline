import json
import sys
import time
from pathlib import Path

import numpy as np
import open_clip
import torch
from PIL import Image

ROOT = Path("data/lfw_home/lfw_funneled")
limit = int(sys.argv[1]) if len(sys.argv) > 1 else 200

paths = sorted(ROOT.rglob("*.jpg"))
step = max(1, len(paths) // limit)
paths = paths[::step][:limit]

model, _, preprocess = open_clip.create_model_and_transforms(
    "ViT-B-32", pretrained="laion2b_s34b_b79k"
)
model.eval()

vecs = []
start = time.time()
for i in range(0, len(paths), 32):
    batch = torch.stack(
        [preprocess(Image.open(p).convert("RGB")) for p in paths[i : i + 32]]
    )
    with torch.no_grad():
        feats = model.encode_image(batch)
        feats = feats / feats.norm(dim=-1, keepdim=True)
    vecs.append(feats.numpy())
    print(f"{min(i + 32, len(paths))}/{len(paths)}", end="\r")

elapsed = time.time() - start
np.save("clip_embeddings.npy", np.vstack(vecs).astype("float32"))
Path("clip_paths.json").write_text(json.dumps([p.as_posix() for p in paths]))
print(f"\n{len(paths)} images in {elapsed:.0f}s = {len(paths) / elapsed:.1f} images/s")