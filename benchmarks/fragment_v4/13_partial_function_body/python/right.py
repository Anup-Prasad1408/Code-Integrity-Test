def transform(values, limit):
    total = 0
    for value in values:
        if value > 0:
            total += value
    if total > limit:
        total = limit
    return total
