using UnityEngine;
namespace Ire {
    // One history per local target so simultaneous contacts from different
    // hands, missiles and partners share the same short burst allowance.
    public sealed class RiftPressure : MonoBehaviour {
        public struct Budget {
            float pressure, last;
            public float Take(float damage,float health,int depth,float now){
                if(!(damage>0) || !(health>0) || depth<4 || depth>6)return damage;
                float single=Mathf.Min(health*(.43f+.04f*(depth-4)),9500f+2600f*(depth-4));
                float window=health*(.59f+.04f*(depth-4));
                return Limit(damage,single,window,now);
            }
            public float TakeWorld(float damage,float health,bool hunt,int grade,float now){
                if(!(damage>0) || !(health>0) || grade<1 || grade>(hunt?12:15))return damage;
                float t=(grade-1)/(hunt?11f:14f);
                float fraction=hunt ? .40f+.14f*t : .43f+.07f*t;
                float single=Mathf.Min(health*fraction,hunt ? 7000f+9100f*t : 9400f+5100f*t);
                return Limit(damage,single,health*(fraction+.16f),now);
            }
            float Limit(float damage,float single,float window,float now){
                // Never amplify damage, even for a 1-HP character. A hit
                // above the knee still benefits from armour and resistance.
                float knee=single*.80f;
                if(damage>knee){
                    float excess=damage-knee;
                    damage=knee+(single-knee)*(excess/(excess+single-knee));
                }
                if(now<last || now-last>.70f)pressure=0;
                else pressure=Mathf.Max(0,pressure-window*(now-last)/.70f);
                last=now;
                damage=Mathf.Min(damage,Mathf.Max(1,window-pressure));
                pressure=Mathf.Min(window,pressure+damage);
                return damage;
            }
        }
        Budget budget;
        int room;
        void OnDisable(){budget=new Budget();room=0;}
        // Four secondary wind strikes have one quarter of a normal
        // coefficient. Tune only those four on Bloodwed's Rift copy.
        public static float Wind(int card,int actor,string name,float amount){
            if(card!=175312 || actor!=183512)return amount;
            switch(name){
            case "Bloodwed_Boss_001_Skill_02_1":
            case "Bloodwed_Boss_001_Skill_03_1":
            case "Bloodwed_Boss_001_Skill_04_2":
            case "Bloodwed_Boss_001_Skill_05_2":
                return Mathf.Max(amount,Mathf.Floor(amount*1.45f));
            default:return amount;
            }
        }
        public static float Incoming(float amount,Affect_Damage hit,MoveController target){
            if(!(amount>0f)||hit==null||target==null||target.HP==null||
               hit.IsDot||hit.IsGuarded()||hit.IsEvaded()||hit.GetAffectType()!=AffectType.Damage)return amount;
            var from=hit.Creator as MonsterController;
            if(from==null||GameMgr.game_data==null)return amount;
            int actor=from.MonsterIndex;
            var game=Attire.CurrentGame;
            if(game==null || game.IsSuspend || game.LocalPlayer!=target)return amount;
            int card=GameMgr.game_data.Index, depth=0, grade=0;
            if(game is WorldBossMgr){
                int series=card==176050 ? 181100 : card==176060 ? 181120 :
                           card==176070 ? 181140 : card==176080 ? 182900 : 0;
                grade=actor-series;
                if(series==0 || grade<1 || grade>(card==176080?12:15))return amount;
            }else{
                if(!((actor>=181000&&actor<=181014)||actor==181018||
                    (actor>=183505&&actor<=183593)))return amount;
                depth=EditionMap.RiftDepth(card);
                if(depth<4||depth>6||!(game is TimeCrackMgr ||
                    (card==175508 && game is GuildRaidMgr)))return amount;
            }
            var p=target.GetComponent<RiftPressure>();
            if(p==null)p=target.gameObject.AddComponent<RiftPressure>();
            if(p.room!=card){p.room=card;p.budget=new Budget();}
            if(grade!=0)return p.budget.TakeWorld(amount,target.HP.maxHealth,card==176080,grade,Time.time);
            return p.budget.Take(Wind(card,from.MonsterIndex,hit.Name,amount),target.HP.maxHealth,depth,Time.time);
        }
    }
}
