int solve(int values[], int count) {
    int total = 0;
    int i = 0;
    while (i < count) {
        int value = values[i];
        total = total + (value > 0 ? value : 0);
        i++;
    }
    return total;
}
