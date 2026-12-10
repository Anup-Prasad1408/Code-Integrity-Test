int transform(int values[], int count, int limit) {
    int total = 0;
    for (int i = 0; i < count; i++) {
        if (values[i] > 0) total += values[i];
    }
    if (total > limit) total = limit;
    return total;
}
