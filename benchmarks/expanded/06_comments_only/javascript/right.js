// Return arithmetic mean; empty input maps to zero.
function average(values) {
    // Avoid division by zero.
    if (values.length === 0) return 0;
    // Accumulate values before dividing.
    var total = values.reduce(function (sum, item) { return sum + item; }, 0);
    return total / values.length;
}
