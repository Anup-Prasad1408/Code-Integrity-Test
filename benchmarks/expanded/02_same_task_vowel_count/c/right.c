int solve(const char *text) {
    int count = 0;
    while (*text != '\0') {
        char ch = *text++;
        if (ch >= 'A' && ch <= 'Z') ch = (char)(ch + 32);
        count += (ch == 'a') + (ch == 'e') + (ch == 'i') + (ch == 'o') + (ch == 'u');
    }
    return count;
}
