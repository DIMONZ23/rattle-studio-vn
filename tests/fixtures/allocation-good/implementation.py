def allocate_packed(available, requests):
    remaining, first, second = available, 0, 0
    while first < (requests >> 4) and remaining > 0:
        first += 1
        remaining -= 1
    while second < (requests & 15) and remaining > 0:
        second += 1
        remaining -= 1
    return first * 65536 + second * 256 + remaining
