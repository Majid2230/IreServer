using UnityEngine;

namespace Ire {
    public static class Siege {
        static bool Encounter(GameMgr game) {
            return game!=null && GameMgr.game_data!=null && !game.IsSuspend &&
                game.CurProcess==GameMgr.GameProcess.Play &&
                (game is TimeCrackMgr || game is GuildRaidMgr || game is WorldBossMgr);
        }

        // Keep the lock only while constructing this particular bolt. No new
        // target selection, extended range, homing, or synthetic damage events.
        public static bool Hold(ShootableController gun) {
            return gun is BallistaController && Encounter(Attire.CurrentGame);
        }
        static bool Vulnerable(MonsterController boss) {
            return boss!=null && boss.HP!=null && boss.HP.IsAlive && !boss.HP.IsInvincible &&
                boss.IsTargetable() && !BossArt.PhaseGuard(boss) && boss.CharacterAnimation!=null &&
                !boss.CharacterAnimation.IsUntouchable() && boss.BackAttackTo==null &&
                boss.BackAttackBy==null && boss.PartAttackBy==null;
        }
        public static void Aim(ShotAction bolt,MoveController creator,MoveController target) {
            if(!(creator is BallistaController) || !Encounter(Attire.CurrentGame) ||
               !Vulnerable(target as MonsterController))return;
            // The target may have moved during the native 1.5s release.
            // Use its current collider centre, retaining the native 15m flight.
            Vector3 direction=target.GetCenter()-bolt.transform.position;
            if(direction.sqrMagnitude>.001f && Vector3.Dot(creator.transform.forward,direction)>0)
                bolt.transform.forward=direction.normalized;
        }

        static bool Listed(GameMgr game,MonsterController boss) {
            var quest=GameMgr.game_data;
            if(game is WorldBossMgr)return boss is BossController;
            if(game is GuildRaidMgr && quest.Index!=175508)return boss is BossController;
            var room=GameMgr.response as BMNet.Res_CreateCrack;
            if(room==null || room.crack_index!=quest.Index || room.boss_data==null ||
               EditionMap.RiftDepth(quest.Index)<1)return false;
            foreach(var entry in room.boss_data)
                if(entry!=null && entry.spawner_type==BMNet.SpawnerType.Boss && entry.index==boss.MonsterIndex)
                    return true;
            return false;
        }
        // Use the stronger of the native hit and the percentage result.
        // Native damage already includes Siege gear and critical strikes.
        internal static float Minimum(float native,float health,float points,bool critical) {
            if(!(native>0f) || !(health>0f) || health>=99999999f)return native;
            float bonus=Mathf.Clamp(points,0f,10000f)*.0001f;
            return Mathf.Max(native,Mathf.Floor(health*.03f*(1f+bonus)*(critical?1.30f:1f)));
        }
        public static float Damage(float amount,Affect_Damage hit,MoveController target) {
            if(!(amount>0f) || hit==null || !(hit.Creator is BallistaController) || hit.IsDot ||
               hit.GetAffectType()!=AffectType.Damage || hit.IsGuarded() || hit.IsEvaded())return amount;
            var game=Attire.CurrentGame;
            var boss=target as MonsterController;
            if(!Encounter(game) || game.LocalPlayer==null || game.LocalPlayer.Ability==null ||
               !Vulnerable(boss) || game.LocalPlayer.TeamType==boss.TeamType || !Listed(game,boss))return amount;
            return Minimum(amount,boss.HP.maxHealth,
                game.LocalPlayer.Ability.GetSkillValue(BMNet.SkillType.AddShootableAttackPower),hit.IsCritical());
        }
    }
}
