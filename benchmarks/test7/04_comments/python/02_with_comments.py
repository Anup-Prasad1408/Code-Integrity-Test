# Calculate factorial.
def factorial(number):
    answer=1  # multiplicative identity
    # Multiply all integers from 2 to number.
    for factor in range(2,number+1):
        answer*=factor
    return answer
print(factorial(6))  # show result
