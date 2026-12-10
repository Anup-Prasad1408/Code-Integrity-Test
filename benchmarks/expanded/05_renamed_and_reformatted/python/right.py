def compute(data):
  accumulator=0
  for element in data:
    if element>=0:
      accumulator=accumulator+element
  return accumulator
