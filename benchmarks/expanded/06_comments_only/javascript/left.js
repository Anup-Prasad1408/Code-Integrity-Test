function average(values) {
    if (values.length === 0) return 0;
    var total = values.reduce(function (sum, item) { return sum + item; }, 0);
    return total / values.length;
}
