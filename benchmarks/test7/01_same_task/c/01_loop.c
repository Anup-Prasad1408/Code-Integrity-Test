#include <stdio.h>
int main(void){int numbers[]={4,-2,7,0,3,-5}; int total=0;
int count=sizeof(numbers)/sizeof(numbers[0]);
for(int i=0;i<count;i++){if(numbers[i]>0){total+=numbers[i];}}
printf("%d\n",total); return 0;}
