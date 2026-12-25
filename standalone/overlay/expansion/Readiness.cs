namespace Ire
{
    // The expansion's Rift cards, statue grades and bounties use a separate
    // player-level target. Never write to the catalog or the combat state.
    public static class Readiness
    {
        static readonly int[] HuntLevels = {22,32,45,58,72,82,90,97,104,110,116,120};
        public static int ForQuest(int rating, SDataQuest quest)
        {
            if (quest == null) return rating;
            int id = quest.Index;
            int grade = quest.QuestLevel;
            if (id == 176080 && grade >= 1 && grade <= HuntLevels.Length)
                return HuntLevels[grade-1];
            int step;
            if (id == 176050 || id == 176060 || id == 176070)
            {
                if (grade < 1 || grade > 15) return rating;
                step = grade - 1;
            }
            else
            {
                int card = id % 100;
                if (grade==1 && id==175311) return 96;
                if (grade==1 && id==175312) return 98;
                if (grade==1 && id==175313) return 111;
                if (grade==1 && id==175412) return 111;
                if (grade==1 && id==175310) return 100;
                if (grade==1 && id==175305) return 99;
                if (grade==1 && id>=175405 && id<=175411)
                    return card==5?111:card==7?110:card==11?109:rating;
                if (grade==1 && id>=175505 && id<=175508) return card==8?120:117+card-5;
                if (id < 175300 || id > 175504 || card > 4 || grade != 1) return rating;
                step = (id / 100 - 1753) * 5 + card;
            }
            // Fifteen stops, rounded to the nearest level from 90 to 120.
            return 90 + (30 * step + 7) / 14;
        }

        public static string Caption(string original, SDataQuest quest)
        {
            if (quest == null) return original;
            int rating = quest.RecommendLevel;
            int target = ForQuest(rating, quest);
            if (target == rating) return original;
            return "Lv" + target + " / Boss" + rating;
        }
    }
}
