def calculate_mean(values):
    accumulated_value=0
    for current_value in values:
        accumulated_value=accumulated_value+current_value
    return accumulated_value/len(values)
print(calculate_mean([3,6,9,12]))
