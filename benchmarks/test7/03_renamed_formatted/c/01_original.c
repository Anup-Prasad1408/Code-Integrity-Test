#include <stdio.h>
double average(const int nums[],int count){int total=0;for(int i=0;i<count;i++){total+=nums[i];}return (double)total/count;}
int main(void){int data[]={3,6,9,12};int count=sizeof(data)/sizeof(data[0]);printf("%.2f\n",average(data,count));return 0;}
