import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.metrics import adjusted_rand_score
from sklearn.preprocessing import normalize

X = normalize(np.load("embeddings.npy"))
labels = np.load("labels.npy")
print(len(set(labels)), "real people,", len(X), "faces\n")

print("eps   clusters  noise  ARI")
for eps in [0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1]:
    pred = DBSCAN(eps=eps, min_samples=3).fit_predict(X)
    n_clusters = len(set(pred)) - (1 if -1 in pred else 0)
    noise = int((pred == -1).sum())
    ari = adjusted_rand_score(labels, pred)
    print(f"{eps:<5} {n_clusters:<9} {noise:<6} {ari:.3f}")