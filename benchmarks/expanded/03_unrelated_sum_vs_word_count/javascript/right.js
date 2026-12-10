function solve(words) {
    var count = 0;
    for (var i = 0; i < words.length; i++) {
        if (words[i].length > 5) count++;
    }
    return count;
}
