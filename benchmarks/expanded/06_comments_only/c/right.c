/* Return arithmetic mean; empty input maps to zero. */
double average(int values[], int count) {
    /* Avoid division by zero. */
    if (count == 0) return 0.0;
    int total = 0;
    /* Accumulate before dividing. */
    for (int i = 0; i < count; i++) total += values[i];
    return (double)total / count;
}
