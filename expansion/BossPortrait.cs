namespace Ire
{
    // Both CrackTabControl.SetList branches pass their complete resource
    // key through here before looking up the shared portrait dictionary.
    // Keep the original monster icon for the detail panel and world bosses.
    public static class BossPortrait
    {
        public static string Path(string path)
        {
            switch (path)
            {
                case "UI/Crack/Morgan_Boss_01": return "UI/Dungeon/Morgan_DungeonBoss_01";
                case "UI/Crack/EasternAdvocate_Boss_01": return "UI/Dungeon/Samurai_DungeonBoss_01";
                case "UI/Crack/Munin_Boss_01": return "UI/Crack/Munin_EliteBoss_001";
                case "UI/Crack/Bloodwed_Boss_01": return "UI/Quest/Bloodwed_Boss_01";
                case "UI/Crack/Prowler_Boss_01": return "UI/Quest/Prowler_Boss_01";
                default: return path;
            }
        }
    }
}
