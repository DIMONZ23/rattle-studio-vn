export function iterativeAdd(base, delta) {
  if (base + delta > 255) return null;
  let result = base;
  while (delta > 0) { result += 1; delta -= 1; }
  return result;
}
