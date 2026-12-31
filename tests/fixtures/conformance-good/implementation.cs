public static class Implementation
{
    public static int? IterativeAdd(int basis,int delta)
    {
        if (basis + delta > 255) return null;
        var result=basis;
        while(delta>0){result++;delta--;}
        return result;
    }
}
