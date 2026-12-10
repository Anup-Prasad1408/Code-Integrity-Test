def factorial(number):
    answer=1
    for factor in range(2,number+1):
        answer*=factor
    return answer
print(factorial(6))
