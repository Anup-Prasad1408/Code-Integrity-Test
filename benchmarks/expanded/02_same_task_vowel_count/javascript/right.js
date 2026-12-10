function solve(value) {
    var lowered = value.toLowerCase();
    return (lowered.match(/[aeiou]/g) || []).length;
}
