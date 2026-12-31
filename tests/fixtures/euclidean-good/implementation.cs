public static class Implementation
{
    public static int? DividePacked(int numerator, int divisor)
    {
        if (divisor == 0) return null;
        int quotient = 0, remainder = numerator;
        while (remainder >= divisor) { quotient++; remainder -= divisor; }
        return quotient * 256 + remainder;
    }
}
