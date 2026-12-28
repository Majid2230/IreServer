using System;
namespace Ire
{
    // Only the damage calculation reads this capped attack level. Player.Level
    // remains the source of truth for inventory, facilities, scenes and saves.
    public static class Endgame
    {
        public static int Grade(int level)
        {
            return level <= 120 ? (level-1)/6 + 1 : Math.Min(23,21+(level-121)/10);
        }
        public static int RewardLevel(int level) { return Math.Min(level,120); }
        public static float Growth(int level)
        {
            return 1f + Math.Max(0,Math.Min(30,level-120))/600f;
        }
        public static int AttackLevel(MoveController who)
        {
            return who is PlayerController ? RewardLevel(who.Level) : who.Level;
        }
        public static float Physical(MoveController who)
        {
            float raw=who.GetAttackPower();
            return who is PlayerController ? raw*Growth(who.Level) : raw;
        }
    }
}
