from pathlib import Path

import numpy as np
import torch
from facenet_pytorch import MTCNN, InceptionResnetV1
from PIL import Image

root = Path("data/lfw_home/lfw_funneled")
people = [p for p in sorted(root.iterdir())
          if p.is_dir() and len(list(p.glob("*.jpg"))) >= 10]

mtcnn = MTCNN(image_size=160, margin=20)
model = InceptionResnetV1(pretrained="vggface2").eval()

embeddings, labels = [], []
for person in people[:50]:
    for img_path in sorted(person.glob("*.jpg"))[:10]:
        face = mtcnn(Image.open(img_path).convert("RGB"))
        if face is None:
            continue
        with torch.no_grad():
            emb = model(face.unsqueeze(0))
        embeddings.append(emb[0].numpy())
        labels.append(person.name)

embeddings = np.array(embeddings)
np.save("embeddings.npy", embeddings)
np.save("labels.npy", np.array(labels))
print(len(embeddings), "faces embedded; shape:", embeddings.shape)
