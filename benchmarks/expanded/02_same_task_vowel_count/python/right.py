def solve(value):
    lowered = value.lower()
    return sum(lowered.count(vowel) for vowel in "aeiou")
