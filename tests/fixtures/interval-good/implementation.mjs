export function overlapPacked(a, b) {
    const s1 = a >> 4, e1 = a & 15, s2 = b >> 4, e2 = b & 15;
    if (s1 > e1 || s2 > e2) return null;
    let length = 0;
    for (let x = 0; x < 16; x++) {
        if (s1 <= x && x < e1 && s2 <= x && x < e2) length++;
    }
    return length;
}
