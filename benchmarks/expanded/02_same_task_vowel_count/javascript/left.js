function solve(text) {
    var count = 0;
    var chars = text.toLowerCase();
    for (var i = 0; i < chars.length; i++) {
        if ("aeiou".indexOf(chars[i]) !== -1) count++;
    }
    return count;
}
