using System;
using BMNet;
using UnityEngine;

namespace Ire
{
    public static partial class Relics
    {
        static readonly EquipSlot[] slots={EquipSlot.Weapons,EquipSlot.Head,EquipSlot.Upper,
            EquipSlot.Lower,EquipSlot.Gloves,EquipSlot.Boots,EquipSlot.Cape};
        static InventoryMgr Inventory { get { return Player.Instance.InvenMgr; } }
        static SDataItem Data(int index){return SystemDataMgr.Instance.ItemMgr.Find(index,true);}
        static SDataItem Data(InventoryData item){return item==null?null:Data(item.item_index);}
        static int Line(SDataItem data){
            int root;
            if(data==null||!int.TryParse(data.Localize,out root))return 0;
            return root;
        }
        static int Family(SDataItem data){
            if(data==null||(int)data.Category!=1)return 0;
            int position=(int)data.Type-100;
            int donor;
            if(data.Group!=null&&data.Group.StartsWith("Return_")&&int.TryParse(data.Group.Substring(7),out donor))
                return 3100000+donor-5000*position;
            return Suit(data.Index,position,Line(data));
        }

        static string Profile {get{return "ire.relics."+WebController.Instance.character_sn+".";}}
        static string RankKey(InventoryData item){return Profile+"temper."+item.inven_sn;}
        static int Rank(InventoryData item){
            return item==null?0:Math.Max(0,Math.Min(3,PlayerPrefs.GetInt(RankKey(item),0)));
        }
        static string LookKey(ItemType type){return Profile+"look."+(int)type;}
        static InventoryData Look(SDataItem data){
            long sn;
            if(data==null||!long.TryParse(PlayerPrefs.GetString(LookKey(data.Type),""),out sn))return null;
            var owned=Inventory.FindEquipmentItem(sn);
            var other=Data(owned);
            return other!=null&&other.Type==data.Type&&other.Prefab!=""?owned:null;
        }
        // Native inventory action, never a wearable mesh.
        const int RemoveCloak=24999;
        static int Model(int index){
            if(index==0||index==RemoveCloak)return index;
            var appearance=Look(Data(index));
            return appearance==null?index:appearance.item_index;
        }

        // Only the assembly of the local character meshes reads these IDs.
        // PlayerSpawner.SetData, SetWeapon and both item lists stay untouched.
        public static GameObject Dress(CombineCharacter self,bool player,bool ghost,GameObject body,int weapon,int[] parts){
            if(player&&!ghost&&GameCore.IsInitialized&&WebController.Instance!=null&&
               WebController.Instance.character_sn>0&&Inventory!=null){
                weapon=Model(weapon);
                parts=(int[])parts.Clone();
                for(int k=0;k<parts.Length;k++)parts[k]=Model(parts[k]);
            }
            return self.Combine(player,ghost,body,weapon,parts);
        }

        sealed class Equipment
        {
            public int root,pairs,armor,blade;
            public bool full;
            readonly int[] families=new int[5];
            public int Pieces(int suit){
                if(suit==0)return 0;
                int n=0;
                foreach(int f in families)if(f==suit)n++;
                return n;
            }
            public Equipment(){
                var weapon=Inventory.GetEquippedItem(slots[0]);
                root=Line(Data(weapon));
                blade=Rank(weapon);
                for(int k=0;k<5;k++){
                    var item=Inventory.GetEquippedItem(slots[k+1]);
                    armor+=Rank(item);
                    families[k]=Family(Data(item));
                    int count=Pieces(families[k]);
                    if(count==2)pairs++;
                    if(count==5)full=true;
                }
            }
        }

        // One snapshot per local actor, also reset on retry with a new game.
        static Equipment worn;
        static MoveController owner,last;
        static GameMgr battle;
        static int chain,count;
        static float hitAt,hurtAt,critAt,comboAt;
        static void Snapshot(GameMgr game,MoveController hero){
            if(owner==hero&&battle==game&&worn!=null)return;
            var loadout=new Equipment();
            owner=hero;battle=game;last=null;count=chain=0;
            hitAt=critAt=comboAt=hurtAt=-100;
            worn=loadout;
        }
        // Same equipment snapshot as Hit, before combat. Keep Hit's lazy path
        // if the local actor appears later or the player respawns.
        internal static void Ready(GameMgr game){
            if(game==null||game is PrologueMgr||game is NetMatchMgr||game.LocalPlayer==null||
               Player.Instance==null||WebController.Instance==null||Inventory==null)return;
            Snapshot(game,game.LocalPlayer);
        }
        public static void Hit(Affect_Damage hit,MoveController target){
            if(hit==null||target==null||hit.Creator==null||hit.GetPhysicalDamage()<=0||
               hit.IsDot||hit.IsEvaded()||hit.IsGuarded())return;
            var game=Attire.CurrentGame;
            if(game==null||game is PrologueMgr||game is NetMatchMgr||WebController.Instance==null||Inventory==null)return;
            var hero=game.LocalPlayer;
            if(hero==null||hero.HP==null||!hero.HP.IsAlive)return;
            bool outgoing=hit.Creator==hero&&target is MonsterController;
            if(!outgoing&&!(target==hero&&hit.Creator is MonsterController))return;
            if(outgoing&&(target.HP==null||!target.HP.IsAlive||BossArt.PhaseGuard(target)))return;
            float now=Time.time;
            Snapshot(game,hero);
            if(!outgoing){
                hurtAt=now;
                int ward=Ward(worn.pairs,worn.full,worn.armor);
                if(ward>0)hit.DecreaseDamage(10000-ward);
                return;
            }
            bool swap=last!=target;
            chain=swap||now-hitAt>2?1:chain+1;
            Strike strike=new Strike{
                life=hero.HP.NormalizedHP,enemy=target.HP.NormalizedHP,
                energy=hero.Stamina==null?1:hero.Stamina.NormalizedST,
                gap=now-hitAt,sinceHurt=now-hurtAt,sinceCrit=now-critAt,sinceCombo=now-comboAt,
                chain=chain,ordinal=++count,critical=hit.IsCritical(),combo=hit.IsSuperCombo(),switched=swap
            };
            if(target.Status!=null){
                strike.staggered=target.Status.IsGroggy;
                if(worn.root==3129600||worn.root==3230000||worn.root==3230120||worn.root==3230320)
                    for(int k=0;k<4;k++)strike.ailing|=target.Status.IsAbnormalActivate((AbnormalType)k);
            }
            last=target;hitAt=now;
            if(strike.critical)critAt=now;
            if(strike.combo)comboAt=now;
            string passive;
            int boost=Boost(Invoke(worn.root,strike,out passive),worn.full,worn.blade);
            // Native helper scales physical damage, groggy and status buildup
            // together, once, preserving every base roll and skill cap.
            if(boost>0)hit.DecreaseDamage(10000+boost);
        }
    }
}
