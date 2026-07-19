"""Pure-Python classification metrics (no numpy/sklearn dependency).

All functions take ``probs`` = predicted probability of the POSITIVE class and
``labels`` = 1 for positive, 0 for negative. In Velora the positive class is a
*good* repayment outcome, so ``probs`` is the model's probability_of_repayment and
a label is 1 for GOOD, 0 for BAD. Shared by the trainer (train-time metrics) and
``performance_service`` (out-of-time evaluation) so both report identical numbers.
"""
import math
from typing import Dict, List, Tuple

_EPS = 1e-12


def sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def log_loss(probs: List[float], labels: List[int]) -> float:
    if not probs:
        return 0.0
    total = 0.0
    for p, y in zip(probs, labels):
        p = min(1 - _EPS, max(_EPS, p))
        total += -(y * math.log(p) + (1 - y) * math.log(1 - p))
    return round(total / len(probs), 6)


def brier(probs: List[float], labels: List[int]) -> float:
    if not probs:
        return 0.0
    return round(sum((p - y) ** 2 for p, y in zip(probs, labels)) / len(probs), 6)


def auc(probs: List[float], labels: List[int]) -> float:
    """ROC AUC via the Mann–Whitney U statistic, with tie handling (rank-average).
    Returns 0.5 when only one class is present (undefined discrimination)."""
    pos = [p for p, y in zip(probs, labels) if y == 1]
    neg = [p for p, y in zip(probs, labels) if y == 0]
    n_pos, n_neg = len(pos), len(neg)
    if n_pos == 0 or n_neg == 0:
        return 0.5
    paired = sorted(zip(probs, labels), key=lambda t: t[0])
    ranks = _average_ranks([p for p, _ in paired])
    rank_sum_pos = sum(r for r, (_, y) in zip(ranks, paired) if y == 1)
    u = rank_sum_pos - n_pos * (n_pos + 1) / 2
    return round(u / (n_pos * n_neg), 6)


def _average_ranks(sorted_values: List[float]) -> List[float]:
    ranks = [0.0] * len(sorted_values)
    i = 0
    while i < len(sorted_values):
        j = i
        while j + 1 < len(sorted_values) and sorted_values[j + 1] == sorted_values[i]:
            j += 1
        avg = (i + j) / 2 + 1  # 1-based average rank for ties
        for k in range(i, j + 1):
            ranks[k] = avg
        i = j + 1
    return ranks


def gini(probs: List[float], labels: List[int]) -> float:
    return round(2 * auc(probs, labels) - 1, 6)


def ks(probs: List[float], labels: List[int]) -> float:
    """Kolmogorov–Smirnov: max separation between the cumulative good/bad
    distributions across score thresholds."""
    pos = sorted([p for p, y in zip(probs, labels) if y == 1])
    neg = sorted([p for p, y in zip(probs, labels) if y == 0])
    if not pos or not neg:
        return 0.0
    thresholds = sorted(set(probs))
    best = 0.0
    for t in thresholds:
        cdf_pos = sum(1 for p in pos if p <= t) / len(pos)
        cdf_neg = sum(1 for p in neg if p <= t) / len(neg)
        best = max(best, abs(cdf_pos - cdf_neg))
    return round(best, 6)


def reliability_bins(
    probs: List[float], labels: List[int], *, bins: int = 10,
) -> List[Dict[str, float]]:
    """Calibration table: for each fixed [0,1] bin, mean predicted vs observed
    positive rate and count."""
    out: List[Dict[str, float]] = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, p in enumerate(probs)
               if (p >= lo and (p < hi or (b == bins - 1 and p <= hi)))]
        if not idx:
            out.append({"bin_lo": round(lo, 3), "bin_hi": round(hi, 3),
                        "count": 0, "predicted": 0.0, "observed": 0.0})
            continue
        pred = sum(probs[i] for i in idx) / len(idx)
        obs = sum(labels[i] for i in idx) / len(idx)
        out.append({"bin_lo": round(lo, 3), "bin_hi": round(hi, 3), "count": len(idx),
                    "predicted": round(pred, 6), "observed": round(obs, 6)})
    return out


def ece(probs: List[float], labels: List[int], *, bins: int = 10) -> float:
    """Expected Calibration Error: sample-weighted mean |predicted − observed|."""
    if not probs:
        return 0.0
    table = reliability_bins(probs, labels, bins=bins)
    n = len(probs)
    return round(sum(row["count"] / n * abs(row["predicted"] - row["observed"])
                     for row in table), 6)


def summary(probs: List[float], labels: List[int], *, bins: int = 10) -> Dict[str, object]:
    """All headline metrics in one dict."""
    return {
        "n": len(probs),
        "n_pos": sum(labels),
        "n_neg": len(labels) - sum(labels),
        "auc": auc(probs, labels),
        "gini": gini(probs, labels),
        "ks": ks(probs, labels),
        "brier": brier(probs, labels),
        "log_loss": log_loss(probs, labels),
        "ece": ece(probs, labels, bins=bins),
        "reliability": reliability_bins(probs, labels, bins=bins),
    }
