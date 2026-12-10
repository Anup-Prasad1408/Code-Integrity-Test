function calculateTotal(items) {
    var result = 0;
    for (var index = 0; index < items.length; index++) {
        if (items[index] >= 0) result += items[index];
    }
    return result;
}
