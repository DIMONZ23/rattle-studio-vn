public static class Implementation
{
    public static int? AllocatePacked(int available, int requests)
    {
        int remaining = available, first = 0, second = 0;
        while (first < (requests >> 4) && remaining > 0) { first++; remaining--; }
        while (second < (requests & 15) && remaining > 0) { second++; remaining--; }
        return first * 65536 + second * 256 + remaining;
    }
}
