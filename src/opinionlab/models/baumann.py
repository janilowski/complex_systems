import numpy as np


def contacts(x, activity, rng, m, beta, r, distance_floor):
    adjacency = np.zeros((len(x), len(x)))
    for i in np.flatnonzero(rng.random(len(x)) < activity):
        # A numerical floor resolves equal opinions; it is not in the paper.
        distance = np.maximum(np.abs(x - x[i]), distance_floor)
        weight = (distance / distance.min()) ** -beta
        weight[i] = 0
        partners = rng.choice(len(x), m, replace=False, p=weight / weight.sum())
        adjacency[partners, i] = 1
        adjacency[i, partners[rng.random(m) < r]] = 1
    return adjacency


def baumann(x, adjacency, K, alpha, dt):
    # Hold contacts fixed across RK4 stages; redraw only for the next step.
    def derivative(state):
        return -state + K * (adjacency @ np.tanh(alpha * state))

    k1 = derivative(x)
    k2 = derivative(x + dt * k1 / 2)
    k3 = derivative(x + dt * k2 / 2)
    k4 = derivative(x + dt * k3)
    return x + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6
