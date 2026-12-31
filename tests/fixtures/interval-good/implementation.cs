public static class Implementation
{
    public static int? OverlapPacked(int a, int b)
    {
        int s1 = a >> 4, e1 = a & 15, s2 = b >> 4, e2 = b & 15;
        if (s1 > e1 || s2 > e2) return null;
        int length = 0;
        for (int x = 0; x < 16; x++)
            if (s1 <= x && x < e1 && s2 <= x && x < e2) length++;
        return length;
    }
}
