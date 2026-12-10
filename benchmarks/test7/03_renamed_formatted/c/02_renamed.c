#include <stdio.h>
double calculate_mean(const int values[],int length){int accumulated_value=0;for(int position=0;position<length;position++){accumulated_value=accumulated_value+values[position];}return (double)accumulated_value/length;}
int main(void){int input_values[]={3,6,9,12};int item_count=sizeof(input_values)/sizeof(input_values[0]);printf("%.2f\n",calculate_mean(input_values,item_count));return 0;}
