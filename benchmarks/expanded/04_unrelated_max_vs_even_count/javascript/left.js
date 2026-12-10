function solve(values) {
    var best = null;
    for (var i = 0; i < values.length; i++) {
        if (best === null || values[i] > best) best = values[i];
    }
    return best;
}
