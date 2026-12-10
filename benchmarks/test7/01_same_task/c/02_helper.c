#include <stdio.h>
int sum_positive(const int values[],int count){int result=0;
for(int i=0;i<count;i++){if(values[i]>0){result+=values[i];}} return result;}
int main(void){int numbers[]={4,-2,7,0,3,-5};
int count=sizeof(numbers)/sizeof(numbers[0]);
printf("%d\n",sum_positive(numbers,count)); return 0;}
