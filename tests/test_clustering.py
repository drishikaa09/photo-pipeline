import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.metrics import adjusted_rand_score
from sklearn.preprocessing import normalize


def test_dbscan_separates_two_synthetic_identities():
    rng = np.random.default_rng(0)
    base = np.eye(8)
    a = base[0] + rng.normal(scale=0.02, size=(10, 8))
    b = base[1] + rng.normal(scale=0.02, size=(10, 8))
    x = normalize(np.vstack([a, b]))
    truth = [0] * 10 + [1] * 10
    pred = DBSCAN(eps=0.5, min_samples=3).fit_predict(x)
    assert adjusted_rand_score(truth, pred) == 1.0