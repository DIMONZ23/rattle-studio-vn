def overlap_packed(a, b):
    s1, e1, s2, e2 = a >> 4, a & 15, b >> 4, b & 15
    if s1 > e1 or s2 > e2:
        return None
    return sum(1 for x in range(16) if s1 <= x < e1 and s2 <= x < e2)
