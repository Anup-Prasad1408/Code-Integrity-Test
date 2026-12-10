int solve(char *words[], int count) {
    int long_count = 0;
    for (int i = 0; i < count; i++) {
        int length = 0;
        while (words[i][length] != '\0') length++;
        if (length > 5) long_count++;
    }
    return long_count;
}
