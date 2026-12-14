"""M3 illustration: one entity-window table, scored by every detector in the module.

Illustrative only. No outputs are shown anywhere in the course (labs are deferred).
Convention used throughout: higher = more abnormal. scikit-learn's own
`score_samples` is "lower = more abnormal" for IsolationForest, LocalOutlierFactor,
OneClassSVM and GaussianMixture, so those are negated here.

Fit on a reference (history) window, score a new window. This is the "fit on history,
score new data" deployment, which is why LocalOutlierFactor is built with novelty=True.
"""

import numpy as np
from sklearn.covariance import MinCovDet
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.mixture import GaussianMixture
from sklearn.neighbors import LocalOutlierFactor, NearestNeighbors
from sklearn.preprocessing import RobustScaler
from sklearn.svm import OneClassSVM


def fit_detectors(X_ref, n_neighbors=20, n_components_pca=3, n_components_gmm=3):
    """Fit the scaler and every detector on the reference window. Returns a flat dict."""
    scaler = RobustScaler().fit(X_ref)
    Z = scaler.transform(X_ref)
    return {
        "scaler": scaler,
        "iforest": IsolationForest(random_state=0).fit(Z),  # contamination left at its default
        "lof": LocalOutlierFactor(n_neighbors=n_neighbors, novelty=True).fit(Z),
        "knn": NearestNeighbors(n_neighbors=n_neighbors).fit(Z),
        "ocsvm": OneClassSVM(nu=0.01, gamma="scale").fit(Z),
        "gmm": GaussianMixture(
            n_components=n_components_gmm, covariance_type="full", random_state=0
        ).fit(Z),
        "mcd": MinCovDet(random_state=0).fit(Z),
        "pca": PCA(n_components=n_components_pca).fit(Z),
    }


def score_new_window(models, X_new):
    """Return {detector name: abnormality array, higher = more abnormal} for a new window.

    Use only on data the detectors were NOT fitted on (LocalOutlierFactor novelty=True
    must not be asked to score its own training rows).
    """
    Z = models["scaler"].transform(X_new)
    pca = models["pca"]
    recon = pca.inverse_transform(pca.transform(Z))
    return {
        "iforest": -models["iforest"].score_samples(Z),
        "lof": -models["lof"].score_samples(Z),
        # distance to the k-th neighbour in the reference window
        "knn": models["knn"].kneighbors(Z)[0][:, -1],
        "ocsvm": -models["ocsvm"].score_samples(Z),
        "gmm": -models["gmm"].score_samples(Z),
        # squared Mahalanobis distance under the robust location and covariance
        "mahalanobis": models["mcd"].mahalanobis(Z),
        "pca_recon": ((Z - recon) ** 2).sum(axis=1),
    }


def reference_scores(models, X_ref):
    """Scores of the reference window, for percentile normalisation. Excludes LOF and kNN,
    whose scores on their own training rows are not comparable to scores on new rows
    (see the module text); score a second held-out history window with `score_new_window`
    instead if those two are in the fusion."""
    Z = models["scaler"].transform(X_ref)
    pca = models["pca"]
    recon = pca.inverse_transform(pca.transform(Z))
    return {
        "iforest": -models["iforest"].score_samples(Z),
        "ocsvm": -models["ocsvm"].score_samples(Z),
        "gmm": -models["gmm"].score_samples(Z),
        "mahalanobis": models["mcd"].mahalanobis(Z),
        "pca_recon": ((Z - recon) ** 2).sum(axis=1),
    }


def to_percentile(new_scores, ref_scores):
    """Fraction of reference scores at or below each new score: a rank-style, unit-free score."""
    ref_sorted = np.sort(ref_scores)
    return np.searchsorted(ref_sorted, new_scores, side="right") / len(ref_sorted)


def fuse(percentiles_by_detector, how="mean"):
    """Combine percentile scores (each in [0, 1]) across detectors."""
    stacked = np.vstack(list(percentiles_by_detector.values()))
    return stacked.mean(axis=0) if how == "mean" else stacked.max(axis=0)


def alerts_for_budget(fused_scores, k):
    """The k most abnormal windows of the day: the alert list sized by the budget, not by a fraction."""
    return np.argsort(fused_scores)[::-1][:k]
