def divide_packed(numerator, divisor):
    if divisor == 0:
        return None
    quotient, remainder = 0, numerator
    while remainder >= divisor:
        quotient += 1
        remainder -= divisor
    return quotient * 256 + remainder
