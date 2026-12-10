#include <stdio.h>
#include <string.h>
int main(void){const char *words[]={"sun","planet","sky","universe","star","galaxy"}; int result=0;
int count=sizeof(words)/sizeof(words[0]);
for(int i=0;i<count;i++){if(strlen(words[i])>4){result+=1;}}
printf("%d\n",result); return 0;}
