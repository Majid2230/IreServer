using System;
using UnityEngine;
using BMNet;

namespace Ire {
    public static class SoloWorkshop {
        public static int Next(int point){ return Math.Min(51,point+5); }
        public static int Rank(int point){ return Math.Max(0,Math.Min(10,(point-1)/5)); }
        public static int Label(int point,int slot){ return slot==-1?Rank(point):point; }

        const int TestKatana = 3150000;
        public static bool ReforgeAllowed(bool native, InventoryData item){
            return native && (item == null || item.item_index != TestKatana);
        }

        public static bool Silence(){
            var game=Util.GetGameManager();
            return game!=null && !(game is PrologueMgr);
        }
        public static bool Skip(int id,Action finished){
            if(id<186120 || id>186150 || !Silence()) return false;
            if(finished!=null)finished();
            return true;
        }
        public static void QuietMot(GuildRaidHUD hud){
            if(GameMgr.game_data==null||GameMgr.game_data.Index!=175508||hud.contribution==null)return;
            var value=hud.contribution;
            if(!value.IsVisible)return;
            var parent=value.Parent;
            if(parent!=null && (parent.name.ToLowerInvariant().Contains("contrib") ||
               (parent.Width<320 && parent.Height<120)))parent.IsVisible=false;
            value.IsVisible=false;
        }

        // Only the local player's current weapon changes the native hit. Never
        // apply a preset to a tutorial actor, a monster or a party member.
        static int Weapon(MoveController who){
            if(!(who is PlayerController))return 0;
            var game=Util.GetGameManager();
            if(game==null || game.LocalPlayer!=who || game is PrologueMgr ||
               Player.Instance==null || Player.Instance.InvenMgr==null)return 0;
            var item=Player.Instance.InvenMgr.GetEquippedItem(EquipSlot.Weapons);
            if(item==null)return 0;
            int id=item.item_index;
            if(id==TestKatana)
                return WebController.Instance!=null && WebController.Instance.character_sn==10000L?id:0;
            if(!PowerMap.Active(id) || (int)who.ElementType!=PowerMap.Primary(id) ||
               (int)who.AbnormalType!=PowerMap.FirstStatus(id))return 0;
            return id;
        }
        static float Factor(int level,float resist){
            // Preserve the native order of operations, including the level-400 branch.
            float f=level<400?resist*(1.15f-level*.001f)/((125f-.25f*level)*level+resist+(400-level)):
                .75f*resist/(25*level+resist);
            return 1-Mathf.Clamp(f,.1f,.95f);
        }
        public static float Elements(MoveController who,MoveController target){
            int id=Weapon(who);
            if(id==TestKatana){
                float sum=0;
                for(int k=0;k<4;k++){
                    var kind=(ElementType)k;
                    sum+=AbilityCalculator.GetElementPower(kind,who.Ability)*Factor(who.Level,target.GetElementResist(kind));
                }
                return sum/Factor(who.Level,target.GetElementResist(who.ElementType));
            }
            if(id==0 || PowerMap.Secondary(id)<0)return who.GetElementPower();
            return ElementsFor(id,who.Ability,who.Level,target);
        }
        // CalculateDamage still applies the primary resistance and move's
        // ElementRate once. Compensate only for the other element. The primary
        // factor can never be zero, even on the most resistant monster.
        internal static float ElementsFor(int id,Ability a,int level,MoveController target){
            float first=Factor(level,target.GetElementResist((ElementType)PowerMap.Primary(id)));
            float second=Factor(level,target.GetElementResist((ElementType)PowerMap.Secondary(id)));
            return PowerView.Power(id,a,false,false)+PowerView.Power(id,a,false,true)*second/first;
        }
        public static void Statuses(MoveController who,MoveController target,float[] power,int rate){
            if(rate<=0)return;
            int id=Weapon(who);
            if(id==0)return;
            if(id==TestKatana){
                for(int i=0;i<4;i++){
                    var kind=(AbnormalType)i;
                    power[i]=AbilityCalculator.GetAbnormalPower(kind,who.Ability)*
                         Mathf.Max(0,1-target.GetAbnormalImmune(kind))*(rate*.0001f);
                }
                return;
            }
            StatusesFor(id,who.Ability,target,power,rate);
        }
        internal static void StatusesFor(int id,Ability a,MoveController target,float[] power,int rate){
            // Replace the native full-budget entry before applying any other
            // on-hit effects. Each channel has its own immunity and threshold.
            for(int i=0;i<2;i++){
                int kind=i==0?PowerMap.FirstStatus(id):PowerMap.SecondStatus(id);
                power[kind]=PowerView.Power(id,a,true,i==1)*
                    Mathf.Max(0,1-target.GetAbnormalImmune((AbnormalType)kind))*(rate*.0001f);
            }
        }
    }
}
