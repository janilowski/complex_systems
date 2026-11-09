def deffuant(x, pairs, epsilon, mu):
    # Each pair compromises from the same pre-contact state.
    x = x.copy()
    for i, j in pairs:
        delta = x[j] - x[i]
        if abs(delta) < epsilon:
            x[i], x[j] = x[i] + mu * delta, x[j] - mu * delta
    return x
