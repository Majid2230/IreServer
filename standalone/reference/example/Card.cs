// Stand-in for a game UI. This executable has no Unity dependencies.
using System;

public static class Card
{
    public static string Caption(int rating)
    {
        return "Boss" + rating;
    }

    public static void Main()
    {
        foreach (int rating in new[] { 120, 80 })
            Console.WriteLine("{0} (rating {1})", Caption(rating), rating);
    }
}
