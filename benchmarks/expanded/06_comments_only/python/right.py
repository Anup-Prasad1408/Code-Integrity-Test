# Return arithmetic mean; an empty input maps to zero.
def average(values):
    # Guard against division by zero.
    if not values:
        return 0
    # Keep numerator and denominator explicit.
    return sum(values) / len(values)
