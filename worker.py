import os

import psycopg
import torch
from confluent_kafka import Consumer, Producer
from facenet_pytorch import MTCNN, InceptionResnetV1
from pgvector.psycopg import register_vector
from PIL import Image

from pipeline_core import (
    NonRetriableError,
    build_dead_letter,
    parse_event,
    process_with_retry,
)
from pipeline_utils import person_from_path

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "localhost:19092")
DLQ_TOPIC = "image-uploaded-dlq"
DSN = (
    f"host={os.environ.get('PG_HOST', '127.0.0.1')} port=5432 "
    "dbname=postgres user=postgres password=postgres"
)


def connect():
    conn = psycopg.connect(DSN, autocommit=True)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    return conn


db = {"conn": connect()}
db["conn"].execute(
    "CREATE TABLE IF NOT EXISTS faces ("
    "id SERIAL PRIMARY KEY, image_path TEXT UNIQUE, person TEXT, "
    "embedding vector(512), created_at timestamptz DEFAULT now())"
)

mtcnn = MTCNN(image_size=160, margin=20)
model = InceptionResnetV1(pretrained="vggface2").eval()


def embed(path):
    try:
        img = Image.open(path).convert("RGB")
    except OSError as e:
        raise NonRetriableError(f"cannot read image: {e}") from e
    face = mtcnn(img)
    if face is None:
        raise NonRetriableError("no face found")
    with torch.no_grad():
        return model(face.unsqueeze(0))[0].numpy()


def store(path, emb):
    try:
        db["conn"].execute(
            "INSERT INTO faces (image_path, person, embedding) VALUES (%s, %s, %s) "
            "ON CONFLICT (image_path) DO NOTHING",
            (path, person_from_path(path), emb),
        )
    except psycopg.OperationalError:
        db["conn"] = connect()
        raise


consumer = Consumer(
    {
        "bootstrap.servers": BOOTSTRAP,
        "group.id": "embed-workers",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    }
)
consumer.subscribe(["image-uploaded"])
dlq = Producer({"bootstrap.servers": BOOTSTRAP})
dlq_errors = []


def on_delivery(err, _msg):
    if err:
        dlq_errors.append(err)


print("worker ready, waiting for events (Ctrl+C to stop)...")
try:
    while True:
        msg = consumer.poll(1.0)
        if msg is None:
            continue
        if msg.error():
            print("kafka error:", msg.error())
            continue
        try:
            path = parse_event(msg.value())
            process_with_retry(path, embed, store)
            print("stored:", path)
        except Exception as e:
            dlq.produce(
                DLQ_TOPIC, build_dead_letter(msg.value(), e), on_delivery=on_delivery
            )
            if dlq.flush(10) > 0 or dlq_errors:
                raise SystemExit("could not write to the dead-letter topic") from e
            print("dead-lettered:", e)
        consumer.commit(message=msg, asynchronous=False)
finally:
    consumer.close()