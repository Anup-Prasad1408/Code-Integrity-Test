int calculate_total(int items[], int length) {
    int result = 0;
    for (int index = 0; index < length; index++) {
        if (items[index] >= 0) result += items[index];
    }
    return result;
}
