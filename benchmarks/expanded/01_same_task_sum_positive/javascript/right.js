function solve(numbers) {
    return numbers.filter(function (number) { return number > 0; })
                  .reduce(function (sum, number) { return sum + number; }, 0);
}
