def calculate_total(items):
    result = 0
    for item in items:
        if item >= 0:
            result += item
    return result
