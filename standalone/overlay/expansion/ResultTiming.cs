using System;

namespace Ire
{
    // Only the result prefabs supply these references. Keep the original
    // TweenBinding events, including LevelUp -> HideLevel -> ViewList.
    public static class ResultTiming
    {
        public static bool Closing(GameMgr game)
        {
            return game != null && game.CurProcess == GameMgr.GameProcess.WaitEnd;
        }

        static void Compress(dfTweenPlayableBase track)
        {
            var group = track as dfTweenGroup;
            if (group != null) {
                group.StartDelay = 0f;
                if (group.Tweens == null) return;
                foreach (var child in group.Tweens) Compress(child);
                return;
            }
            var step = track as dfTweenComponentBase;
            if (step == null) return; // some reward groups have empty slots
            step.StartDelay *= .12f;
            step.Length = Math.Min(step.Length, step is dfTweenFloat ? .075f : .055f);
        }

        public static void Prepare(dfTweenGroup banner, dfTweenGroup rewards,
                                   dfTweenPlayableBase list, dfTweenVector3 level,
                                   bool leveled)
        {
            // The built-in banner has a 0.5s group wait. A victory also
            // waits 3.5s before playing its 2s scale animation.
            if (banner == null || banner.Tweens == null) return;
            foreach (var child in banner.Tweens) {
                var title = child as dfTweenComponentBase;
                if (title == null || title.Length < 1f) continue;
                banner.StartDelay = 0f;
                title.StartDelay = 0f;
                title.Length = rewards == null ? .82f : (leveled ? .20f : .43f);
                Compress(rewards);
                Compress(list);
                Compress(level);
            }
        }

        // The mission and level-up bursts are transient clones parented to
        // the HUD. Never let their original long flashes cover the rewards.
        public static void EndBurst(UnityEngine.GameObject burst)
        {
            if (burst != null) UnityEngine.Object.Destroy(burst, .36f);
        }
    }
}
