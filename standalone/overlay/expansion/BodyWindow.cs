using System;
using UnityEngine;

namespace Ire
{
    // The player prefabs in 251 use a BoxCollider for every StartBodyAction.
    // Mecanim can emit start and end in one Update, with no intervening physics
    // step. Check the actual closing pose only in that case. Never widen the box,
    // sweep past its end, or replace a physics sample that already occurred.
    public static class BodyWindow
    {
        // Squared distance from a point to the box is convex along the capsule
        // axis. Its derivative has the sign of Dot(gap, axis). Bisect to float
        // precision, accepting only a point that is actually inside the radius.
        internal static bool Touches(Vector3 center, Vector3 axis, Vector3 half, float radius)
        {
            if (!(radius > 0 && half.x > 0 && half.y > 0 && half.z > 0)) return false;
            float lo = -1, hi = 1, t = 0;
            for (int i = 0; i < 26; i++)
            {
                Vector3 p = center + axis * t;
                Vector3 gap = p - Vector3.Max(-half, Vector3.Min(half, p));
                if (gap.sqrMagnitude <= radius * radius) return true;
                float slope = Vector3.Dot(gap, axis);
                if (slope == 0) return false;
                if (slope > 0) hi = t;
                else lo = t;
                t = i == 0 ? (slope > 0 ? lo : hi) : (lo + hi) * .5f;
                if (lo == hi) break;
            }
            return false;
        }

        public static void Sample(MoveController creator, SDataAction data, Collider volume,
                                  int layers, Action<Collider> onHit)
        {
            var hero = creator as PlayerController;
            var monster = creator as MonsterController;
            var box = volume as BoxCollider;
            if (creator == null || !creator.isActiveAndEnabled || creator.IsNetPlayer() ||
                creator.HP == null || !creator.HP.IsAlive || creator.IsBackAttacking || creator.IsPartAttacking ||
                data == null || data.Type != ActionType.Body || data.Target != Target.ToEnemy ||
                String.IsNullOrEmpty(data.AffectName) || box == null || !box.enabled || !box.isTrigger ||
                !box.gameObject.activeInHierarchy || box.gameObject.layer != LayerMask.NameToLayer("projectile"))
                return;
            var game = Attire.CurrentGame;
            if (game == null || game is NetMatchMgr || game is PrologueMgr || game.IsSuspend ||
                game.CurProcess != GameMgr.GameProcess.Play) return;
            if (monster != null)
            {
                // Two Faint strikes can open and close between physics steps.
                // Only their real closing pose against the local hero qualifies.
                if ((data.Name != "Faint_EliteBoss_001_Handle" && data.Name != "Faint_EliteBoss_001_Chain") ||
                    BossArt.PhaseGuard(monster)) return;
                hero = game.LocalPlayer;
                if (hero == null || !hero.isActiveAndEnabled || hero.IsNetPlayer() || hero.HP == null ||
                    !hero.HP.IsAlive || hero.HP.IsInvincible || hero.IsPartAttacking || hero.IsBackAttacking ||
                    hero.CharacterAnimation == null || hero.CharacterAnimation.IsUntouchable()) return;
            }
            else if (hero == null || game.LocalPlayer != hero) return;
            var effect = creator.GetAffect(data.AffectName);
            if (effect == null || effect.Type != AffectType.Damage || effect.NumDot != 1) return;
            layers &= creator.GetHostileLayers();
            if (layers == 0) return;
            Transform t = box.transform;
            Vector3 center = t.TransformPoint(box.center);
            Vector3 size = Vector3.Scale(t.lossyScale, box.size);
            Vector3 half = new Vector3(Mathf.Abs(size.x), Mathf.Abs(size.y), Mathf.Abs(size.z)) * .5f;
            Quaternion inv = Quaternion.Inverse(t.rotation);
            if (monster != null)
            {
                var target = hero.CharacterController;
                if (target != null && target.enabled && !target.isTrigger && target.gameObject.activeInHierarchy &&
                    (layers & (1 << target.gameObject.layer)) != 0 && Intersects(target, inv, center, half))
                    onHit(target);
                return;
            }
            // 251 lacks OverlapBox. Its sphere query is only a broad phase.
            foreach (var other in Physics.OverlapSphere(center, half.magnitude, layers))
            {
                if (game == null || game.IsSuspend || game.CurProcess != GameMgr.GameProcess.Play ||
                    hero == null || !hero.HP.IsAlive || box == null || !box.enabled) break;
                var cc = other as CharacterController;
                if (cc == null || !cc.enabled || cc.isTrigger || !cc.gameObject.activeInHierarchy ||
                    (layers & (1 << cc.gameObject.layer)) == 0) continue;
                var enemy = cc.GetComponent<MonsterController>();
                if (enemy == null || !enemy.isActiveAndEnabled || enemy.CharacterController != cc ||
                    enemy.IsNetPlayer() || enemy.HP == null || !enemy.HP.IsAlive || enemy.HP.IsInvincible ||
                    enemy.IsPartAttacking || enemy.IsBackAttacking || enemy.CharacterAnimation == null ||
                    enemy.CharacterAnimation.IsUntouchable() || BossArt.PhaseGuard(enemy)) continue;
                if (Intersects(cc, inv, center, half)) onHit(BodyContact.Resolve(cc));
            }
        }

        static bool Intersects(CharacterController cc, Quaternion inv, Vector3 center, Vector3 half)
        {
            var tr = cc.transform;
            Vector3 scale = tr.lossyScale;
            float radius = cc.radius * Mathf.Max(Mathf.Abs(scale.x), Mathf.Abs(scale.z));
            float stem = Mathf.Max(0f, cc.height * Mathf.Abs(scale.y) * .5f - radius);
            Vector3 local = inv * (tr.TransformPoint(cc.center) - center);
            return Touches(local, inv * (Vector3.up * stem), half, radius);
        }
    }
}
