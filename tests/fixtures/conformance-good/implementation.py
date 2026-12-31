def iterative_add(base, delta):
    if base + delta > 255:
        return None
    result = base
    while delta > 0:
        result += 1
        delta -= 1
    return result
