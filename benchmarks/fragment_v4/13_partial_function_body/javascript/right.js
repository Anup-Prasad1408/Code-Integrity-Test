function transform(values, limit) {
  let total = 0;
  for (const value of values) {
    if (value > 0) total += value;
  }
  if (total > limit) total = limit;
  return total;
}
