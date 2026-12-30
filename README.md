![CI](https://github.com/drishikaa09/photo-pipeline/actions/workflows/ci.yml/badge.svg)

# photo-pipeline

A searchable photo library built as a data, DevOps and AI project. Face embeddings
flow through Kafka to Kubernetes workers into a vector database, a PySpark job
processes the full dataset, Terraform and CI manage the infrastructure, and CLIP
adds text search. Everything runs locally and uses free tools only.

**Stack:** Python, PyTorch (facenet-pytorch, open_clip), Redpanda (Kafka), Kubernetes
(kind), Postgres with pgvector, PySpark, FAISS, Streamlit, Terraform, LocalStack,
GitHub Actions, Docker.
**Data:** Labeled Faces in the Wild (LFW), 13,233 images. It is for research use and
is not included in this repo.

## Architecture
```mermaid
flowchart LR
  subgraph Stream["Streaming path, phases 2-3"]
    P[Producer] --> K[(Redpanda topic, 3 partitions)]
    K --> W[Worker pods on kind]
    W --> PG[(Postgres with pgvector)]
  end
  subgraph Batch["Batch path, phase 5"]
    IMG[LFW images] --> SP[PySpark job in Docker]
    SP --> PQ[(Partitioned Parquet)]
    PQ --> SQL[Spark SQL stats and near-duplicates]
  end
  subgraph Search["Search, phase 6"]
    IMG --> CL[CLIP embeddings]
    CL --> FX[FAISS index]
    FX --> UI[Streamlit app]
  end
  subgraph Infra["Infra and CI, phase 4"]
    TF[Terraform] --> LS[LocalStack: S3, SQS, DynamoDB]
    GH[GitHub Actions] --> CI[Lint, tests, Terraform check, image to GHCR]
  end
```

## Phase 1: face clustering (LFW)
- Model: facenet-pytorch (InceptionResnetV1, VGGFace2 weights), 512-d embeddings
- Clustering: DBSCAN on L2-normalized embeddings, min_samples=3
- 500 faces, 50 identities: best eps=0.8 gives 48 clusters, 20 unassigned, ARI 0.864
- eps was tuned on labeled data, so this is an optimistic estimate

## Phases 2-3: event-driven pipeline on Kubernetes
Image path events go through Redpanda (Kafka) to worker pods on a local kind
cluster; each worker computes a face embedding and stores it in Postgres with pgvector.
Similarity search returns other photos of the same person first.

### Benchmarks (500 images, 1 thread per worker, single laptop, single runs)
| Workers | Seconds | Images/min |
|---|---|---|
| 1 (cold file cache) | 122 | 245 |
| 1 (warm) | 74 | 404 |
| 3 (warm) | 17 / 14 | 1,786 / 2,077 |

The speedup from 1 to 3 workers is more than 3x, which I have not fully explained.
These are single runs, so treat the ratio as approximate.

## Phase 4: Terraform and CI
- Terraform defines an S3 bucket, an SQS queue with a dead-letter queue, and a
  DynamoDB table. It is tested against LocalStack 4.14, which needs no account or token.
- GitHub Actions runs on every push: ruff lint, pytest, a Terraform format, validate,
  apply and drift check against a LocalStack service container, and a worker image
  build that is pushed to GitHub Container Registry on main.

## Phase 5: PySpark batch job over full LFW
- Spark (local[3], in Docker) runs the face model over all 13,233 images and writes
  partitioned Parquet (26 partitions by first letter of name). All 13,233 images
  produced an embedding.
- Spark SQL: 5,749 people; 4,069 have a single image, 158 have 10 or more.
- Near-duplicate detection: embeddings compared only within the same person
  (242,257 pairs instead of about 87M); 9 pairs above cosine 0.98.
- I used mapPartitions instead of mapInPandas because Arrow failed on the
  container's Java version.

## Phase 6: text search over photos (CLIP + FAISS)
- open_clip ViT-B/32 image embeddings for all 13,233 images on CPU: 498 s (26.6 images/s)
- FAISS exact inner-product index (cosine similarity on unit vectors). Search over 13k
  vectors is instant, so no approximate index was needed.
- Streamlit UI (app.py) shows the matching photos.
- Limitation: LFW is mostly face portraits, so queries work on visible attributes
  (clothing, glasses, background objects), not scenes.

## How to run
```
# data (about 230 MB) into ./data
python -c "from sklearn.datasets import fetch_lfw_people; fetch_lfw_people(data_home='data', min_faces_per_person=10, download_if_missing=True)"

# phases 1-3: embeddings, Kafka, workers
python embed.py && python cluster.py
docker compose up -d
kind create cluster --name photo
kind load docker-image photo-worker:0.1 --name photo
kubectl apply -f k8s/worker.yaml
python producer.py 500

# phase 4: infrastructure against LocalStack
docker run -d --name localstack -p 127.0.0.1:4566:4566 localstack/localstack:4.14
cd infra && terraform init && terraform apply

# phase 5: Spark
docker build -f Dockerfile.spark -t photo-spark:0.1 .
docker run --rm -v <lfw_funneled path>:/data/lfw_funneled:ro -v <out path>:/out photo-spark:0.1 python spark_embed.py

# phase 6: search app (separate Python 3.11 env: torch CPU, open_clip_torch, faiss-cpu, streamlit)
python embed_clip.py 13233
streamlit run app.py
```
Known limitation: `k8s/worker.yaml` hard-codes the Docker container IPs for Redpanda
and Postgres, so they must be updated after Docker restarts.