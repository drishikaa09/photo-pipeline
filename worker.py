import json
import os
from pathlib import Path

import psycopg
import torch
from confluent_kafka import Consumer
from facenet_pytorch import MTCNN, InceptionResnetV1
from pgvector.psycopg import register_vector
from PIL import Image

conn = psycopg.connect(
    f"host={os.environ.get('PG_HOST', '127.0.0.1')} port=5432 dbname=postgres user=postgres password=postgres",
    autocommit=True,
)
conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
register_vector(conn)
conn.execute(
    "CREATE TABLE IF NOT EXISTS faces ("
    "id SERIAL PRIMARY KEY, image_path TEXT UNIQUE, "
    "person TEXT, embedding vector(512))"
)

mtcnn = MTCNN(image_size=160, margin=20)
model = InceptionResnetV1(pretrained="vggface2").eval()

c = Consumer({
    "bootstrap.servers": os.environ.get("KAFKA_BOOTSTRAP", "localhost:19092"),
    "group.id": "embed-workers",
    "auto.offset.reset": "earliest",
})
c.subscribe(["image-uploaded"])
print("worker ready, waiting for events (Ctrl+C to stop)...")

try:
    while True:
        msg = c.poll(1.0)
        if msg is None:
            continue
        if msg.error():
            print("kafka error:", msg.error())
            continue
        try:
            path = json.loads(msg.value())["image_path"]
            face = mtcnn(Image.open(path).convert("RGB"))
            if face is None:
                print("no face found:", path)
                continue
            with torch.no_grad():
                emb = model(face.unsqueeze(0))[0].numpy()
            person = Path(path).parent.name
            conn.execute(
                "INSERT INTO faces (image_path, person, embedding) "
                "VALUES (%s, %s, %s) ON CONFLICT (image_path) DO NOTHING",
                (path, person, emb),
            )
            print("stored:", path)
        except Exception as e:  # noqa: BLE001 - keep consuming if one message fails
            print("failed:", msg.value(), "->", e)
finally:
    c.close()
    conn.close()