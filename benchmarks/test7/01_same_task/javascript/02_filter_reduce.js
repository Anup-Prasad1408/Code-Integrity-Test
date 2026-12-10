const numbers=[4,-2,7,0,3,-5];
const total=numbers.filter(value=>value>0).reduce((sum,value)=>sum+value,0);
console.log(total);
