"""Population metrics on the shared five-category opinion scale."""

from itertools import groupby

import numpy as np

CATEGORIES = np.arange(-2, 3)
GROUP_PERCENT = 10
MAX_NEUTRAL_PERCENT = 10
MIN_CAMP_PERCENT = 20
MIN_CAMP_GAP = 1.0
NEAR_CONSENSUS_PERCENT = 90
STABLE_TRANSITIONS = 5
MAX_MEAN_CHANGE = 0.025
MAX_TOTAL_VARIATION = 0.05


def _camp_gap(counts):
    negative, positive = counts[:2], counts[3:]
    if not negative.any() or not positive.any():
        return 0.0
    return float((np.average(CATEGORIES[3:], weights=positive)
                  - np.average(CATEGORIES[:2], weights=negative)) / 2)


def measure(bins):
    bins = np.asarray(bins, dtype=int)
    counts = np.bincount(bins + 2, minlength=len(CATEGORIES))
    shares = counts / len(bins)
    significant = np.sort(counts[100 * counts >= GROUP_PERCENT * len(bins)])
    dominant_gap = None
    if len(significant) >= 2:
        leaders = CATEGORIES[counts >= significant[-2]]
        if len(leaders) == 2:
            dominant_gap = float((leaders[1] - leaders[0]) / 2)

    # A flat peak counts once. Padding lets endpoint categories be modes.
    heights = [-1, *(height for height, _ in groupby(counts)), -1]
    peaks = sum(1 for left, peak, right in zip(heights, heights[1:], heights[2:])
                if left < peak > right and 100 * peak >= GROUP_PERCENT * len(bins))
    return {
        "mean": float(np.mean(bins / 2)), "variance": float(np.var(bins / 2)),
        **{f"share_{category}": float(share) for category, share in zip(CATEGORIES, shares)},
        "group_count": len(significant), "dominant_gap": dominant_gap, "camp_gap": _camp_gap(counts),
        "bimodal": int(peaks == 2),
    }


def _classify(counts, gap, stable, group_percent, neutral_percent):
    n = counts.sum()
    groups = int(np.count_nonzero(100 * counts >= group_percent * n))
    occupied = np.flatnonzero(counts)
    if len(occupied) == 1:
        regime = "consensus"
    elif 100 * counts.max() >= NEAR_CONSENSUS_PERCENT * n and occupied[-1] - occupied[0] == 1:
        regime = "near_consensus"
    elif (100 * min(counts[:2].sum(), counts[3:].sum()) >= MIN_CAMP_PERCENT * n
          and 100 * counts[2] <= neutral_percent * n and gap >= MIN_CAMP_GAP):
        regime = "polarization"
    elif stable and groups >= 3:
        regime = "fragmentation"
    elif stable and groups == 2:
        regime = "two_groups"
    else:
        regime = "ambiguous"
    return {"regime": regime, "group_count": groups}


def summarize(history):
    history = np.asarray(history, dtype=int)
    tail = history[-(STABLE_TRANSITIONS + 1):]
    counts = np.array([np.bincount(bins + 2, minlength=len(CATEGORIES)) for bins in tail])
    stable = None
    if len(tail) > STABLE_TRANSITIONS:
        # Both distances have denominator 2N on the integer category scale.
        denominator = 2 * history.shape[1]
        change = np.abs(np.diff(tail, axis=0)).sum(axis=1) / denominator
        tv = np.abs(np.diff(counts, axis=0)).sum(axis=1) / denominator
        stable = bool(np.all((change <= MAX_MEAN_CHANGE) & (tv <= MAX_TOTAL_VARIATION)))

    final = counts[-1]
    gap = _camp_gap(final)
    result = _classify(final, gap, stable, GROUP_PERCENT, MAX_NEUTRAL_PERCENT)
    return {
        **result, "stable": stable,
        "consensus_bin": int(CATEGORIES[final.argmax()]) if result["regime"] == "consensus" else None,
        "sensitivity": {
            "group_share_05": _classify(final, gap, stable, 5, MAX_NEUTRAL_PERCENT),
            "group_share_15": _classify(final, gap, stable, 15, MAX_NEUTRAL_PERCENT),
            "neutral_cap_05": _classify(final, gap, stable, GROUP_PERCENT, 5),
            "neutral_cap_15": _classify(final, gap, stable, GROUP_PERCENT, 15),
        },
    }
