import json
from pathlib import Path

import faiss
import numpy as np
import open_clip
import streamlit as st
import torch

st.set_page_config(page_title="Photo search", layout="wide")


@st.cache_resource
def load():
    emb = np.load("clip_embeddings.npy")
    paths = json.loads(Path("clip_paths.json").read_text())
    index = faiss.IndexFlatIP(emb.shape[1])
    index.add(emb)
    model, _, _ = open_clip.create_model_and_transforms(
        "ViT-B-32", pretrained="laion2b_s34b_b79k"
    )
    model.eval()
    return index, paths, model, open_clip.get_tokenizer("ViT-B-32")


index, paths, model, tokenizer = load()

st.title("Search 13,233 photos with text")
query = st.text_input("Describe what you are looking for", "a woman in a red jacket")
k = st.slider("Results", 4, 24, 12)

if query:
    with torch.no_grad():
        q = model.encode_text(tokenizer([query]))
        q = q / q.norm(dim=-1, keepdim=True)
    scores, ids = index.search(q.numpy().astype("float32"), k)
    cols = st.columns(4)
    for n, (s, i) in enumerate(zip(scores[0], ids[0])):
        p = Path(paths[i])
        cols[n % 4].image(str(p), caption=f"{p.parent.name} ({s:.3f})")