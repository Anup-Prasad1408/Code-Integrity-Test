int compute(int data[], int size){int accumulator=0;for(int cursor=0;cursor<size;cursor++){if(data[cursor]>=0){accumulator=accumulator+data[cursor];}}return accumulator;}
