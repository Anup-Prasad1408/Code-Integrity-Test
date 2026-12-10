function solve(values) {
    var count = 0;
    for (var i = 0; i < values.length; i++) {
        if (values[i] % 2 === 0) count++;
    }
    return count;
}
