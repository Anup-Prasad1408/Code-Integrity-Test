#include <stdio.h>
int main(void){int values[]={2,5,8,11,14,17}; int result=0;
int count=sizeof(values)/sizeof(values[0]);
for(int i=0;i<count;i++){if(values[i]>0){result+=values[i];}}
printf("%d\n",result); return 0;}
