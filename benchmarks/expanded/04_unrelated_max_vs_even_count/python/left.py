def solve(values):
    best = None
    for value in values:
        if best is None or value > best:
            best = value
    return best
