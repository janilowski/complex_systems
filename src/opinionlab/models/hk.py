import numpy as np


def hk(x, adjacency, epsilon):
    # Self-confidence keeps isolated agents defined; all rows use the old x.
    trusted = ((adjacency != 0) | np.eye(len(x), dtype=bool)) & (
        np.abs(x[:, None] - x) <= epsilon
    )
    return trusted @ x / trusted.sum(axis=1)
