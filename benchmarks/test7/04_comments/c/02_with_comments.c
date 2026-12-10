#include <stdio.h>
// Calculate factorial.
int main(void){int number=6;int answer=1; // multiplicative identity
// Multiply all integers from 2 to number.
for(int factor=2;factor<=number;factor++){answer*=factor;}printf("%d\n",answer);return 0; // show result
}
