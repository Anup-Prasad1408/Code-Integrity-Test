function solve(values) {
    var total = 0;
    for (var i = 0; i < values.length; i++) {
        if (values[i] > 0) total += values[i];
    }
    return total;
}
