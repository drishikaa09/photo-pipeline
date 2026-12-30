import json
import sys
from pathlib import Path

import faiss
import numpy as np
import open_clip
import torch

emb = np.load("clip_embeddings.npy")
paths = json.loads(Path("clip_paths.json").read_text())
index = faiss.IndexFlatIP(emb.shape[1])
index.add(emb)

model, _, _ = open_clip.create_model_and_transforms(
    "ViT-B-32", pretrained="laion2b_s34b_b79k"
)
model.eval()
tokenizer = open_clip.get_tokenizer("ViT-B-32")

query = " ".join(sys.argv[1:]) or "a woman in a red jacket"
with torch.no_grad():
    q = model.encode_text(tokenizer([query]))
    q = q / q.norm(dim=-1, keepdim=True)
scores, ids = index.search(q.numpy().astype("float32"), 8)
print(f"Query: {query}")
for s, i in zip(scores[0], ids[0]):
    print(f"{s:.3f}  {paths[i]}")