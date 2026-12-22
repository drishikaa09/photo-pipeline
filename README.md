![CI](https://github.com/drishikaa09/photo-pipeline/actions/workflows/ci.yml/badge.svg)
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
