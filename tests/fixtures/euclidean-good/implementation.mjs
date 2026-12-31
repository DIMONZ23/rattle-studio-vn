export function dividePacked(numerator, divisor) {
  if (divisor === 0) return null;
  let quotient = 0, remainder = numerator;
  while (remainder >= divisor) { quotient++; remainder -= divisor; }
  return quotient * 256 + remainder;
}
