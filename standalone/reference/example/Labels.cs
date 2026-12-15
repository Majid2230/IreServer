// This separate library supplies a display rule for one fictional encounter.
public static class Labels
{
    public static string Decorate(string original, int rating)
    {
        return rating == 120 ? "Lv100 / " + original : original;
    }
}
