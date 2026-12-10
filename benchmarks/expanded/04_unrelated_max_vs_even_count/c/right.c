int solve(int values[], int count) {
    int even_count = 0;
    for (int i = 0; i < count; i++) {
        if (values[i] % 2 == 0) even_count++;
    }
    return even_count;
}
