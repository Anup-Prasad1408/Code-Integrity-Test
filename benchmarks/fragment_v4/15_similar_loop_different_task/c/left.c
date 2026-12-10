int sum_positive(int values[], int n) { int total=0; for(int i=0;i<n;i++) { if(values[i]>0) total += values[i]; } return total; }
