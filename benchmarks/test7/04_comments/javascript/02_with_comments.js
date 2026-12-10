// Calculate factorial.
function factorial(number){let answer=1; // multiplicative identity
// Multiply all integers from 2 to number.
for(let factor=2;factor<=number;factor++){answer*=factor;}return answer;}
console.log(factorial(6)); // show result
