function calculateMean(values){let accumulatedValue=0;for(const currentValue of values){accumulatedValue=accumulatedValue+currentValue;}return accumulatedValue/values.length;}
console.log(calculateMean([3,6,9,12]));
