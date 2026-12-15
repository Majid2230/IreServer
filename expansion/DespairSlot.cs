using System;
using System.Collections;
using UnityEngine;

namespace Ire
{
    // The Bridge owns one character-wide slot. It never borrows equipment
    // sockets, edits a preset, or counts as a normal inventory shard.
    public static class DespairSlot
    {
        internal static readonly string[] Names={"Empty","Bloodlust","Retaliation","Last Stand",
            "Executioner","Momentum","Second Wind","Predator","Phantom"};
        internal static readonly string[] Effects={"","Defeating an enemy restores 2% of your maximum HP.",
            "A successful parry grants +12% attack for 5 seconds.",
            "Gain 15% defence when below 25% HP.",
            "Deal 8% more damage to staggered enemies.",
            "Chain hits within 3 seconds for +1% per hit, up to 5%. Taking damage breaks the chain.",
            "Survive one fatal hit per battle with 1 HP.",
            "Deal 10% more damage against enemies above 90% HP.",
            "A perfect dodge restores 10% of maximum stamina, once per roll."};
        static long character,revision;
        static int sequence;
        internal static int Balance,Owned,Selected,Milestones,Packages;
        internal static bool Ready,Busy;
        internal static string Note="";
        internal static bool Owns(int index){return (Owned & (1<<(index-1)))!=0;}
        internal static void Read(MonoBehaviour owner){Request(owner,-1);}
        internal static void Request(MonoBehaviour owner,int action){
            if(owner==null||WebController.Instance==null||WebController.Instance.character_sn<=0)return;
            long sn=WebController.Instance.character_sn;
            if(sn!=character){
                character=sn;Balance=Owned=Selected=Milestones=Packages=0;
                revision=0;Ready=Busy=false;
            }
            if(action>=0&&(!Ready||Busy))return;
            // A new scene can interrupt a refresh. Only its newest reply wins.
            Note="";Busy=true;
            owner.StartCoroutine(Sync(++sequence,sn,action));
        }
        static IEnumerator Sync(int seq,long sn,int action){
            string packet="{\"pid\":91546,\"packet\":{\"profile\":\""+LocalServices.Profile()+
                "\",\"character\":"+sn+",\"action\":"+action+",\"revision\":"+revision+
                ",\"balance\":"+Balance+"}}";
            using(var w=new WWW(LocalServices.Region,System.Text.Encoding.UTF8.GetBytes(packet))){
                float end=Time.realtimeSinceStartup+10;
                while(!w.isDone&&Time.realtimeSinceStartup<end)yield return null;
                if(sequence!=seq)yield break;
                try{
                    if(!w.isDone||!String.IsNullOrEmpty(w.error))throw new Exception();
                    string[] a=w.text.Split('|');
                    if(a.Length!=8||a[0]!="46")throw new Exception();
                    long rev=long.Parse(a[1]);int b=int.Parse(a[2]),mask=int.Parse(a[3]),slot=int.Parse(a[4]),
                        paid=int.Parse(a[5]),boxes=int.Parse(a[6]);
                    if(rev<revision||b<0||mask<0||mask>255||slot<0||slot>8||
                       slot!=0&&(mask&(1<<(slot-1)))==0||paid<0||paid>63||boxes<0||boxes>1023)
                        throw new Exception();
                    revision=rev;Balance=b;Owned=mask;Selected=slot;Milestones=paid;Packages=boxes;
                    Note=a[7];Ready=true;
                }catch(Exception){Ready=false;Note="Unable to refresh. Check the connection and retry.";}
                Busy=false;
            }
        }

        // Snapshot the equipped passive for the battle. Revives and phase
        // changes do not renew Second Wind or carry a chain to another run.
        static GameMgr game;
        static int skill,chain;
        static bool spent;
        static float retaliation,lastContact;
        internal static void Begin(GameMgr gm){
            Attire.Begin(gm);
            game=gm;skill=WebController.Instance!=null&&WebController.Instance.character_sn==character?Selected:0;
            spent=false;chain=0;retaliation=lastContact=-10;
            // Record the start of each roll even before the first incoming hit.
            if(skill==8)CombatView.Enter(gm);
        }
        static bool Local(MoveController hero){
            return game!=null&&!(game is NetMatchMgr)&&!(game is PrologueMgr)&&!game.IsSuspend&&
                hero!=null&&hero==game.LocalPlayer&&!hero.IsNetPlayer()&&hero.HP!=null&&hero.HP.IsAlive;
        }
        public static bool Parry(bool success,PlayerController hero){
            if(success)Attire.Parry(hero);
            if(success&&skill==2&&Local(hero))retaliation=game.PlayTime+5;
            return success;
        }
        public static float Defence(float current,MoveController target){
            return skill==3&&Local(target)&&target.HP.NormalizedHP<.25f?current*1.15f:current;
        }
        public static Affect_Damage Defeated(MonsterController target,Affect_Damage hit){
            if(skill==1&&hit!=null&&hit.Creator is PlayerController&&Local(hit.Creator)&&
               !(hit is Affect_KillMySelf)&&target!=null&&target.HP!=null&&!target.HP.IsAlive){
                HP hp=hit.Creator.HP;
                float heal=Math.Min(hp.maxHealth*.02f,hp.maxHealth-hp.health);
                if(heal>0)hp.AddHP(heal);
            }
            return hit;
        }
        internal static bool Phantom(PlayerController hero){return skill==8&&Local(hero)||Attire.Observe(hero);}
        internal static void Dodge(PlayerController hero){
            Attire.Dodge(hero);
            if(skill!=8||!Local(hero)||hero.Stamina==null)return;
            var s=hero.Stamina;
            s.stamina=Math.Min(s.maxStamina,s.stamina+.10f*s.maxStamina);
        }
        internal static void Applied(HP hp,Affect_Damage hit,bool suspended,float before){
            if(skill==0||suspended||game==null||game.IsSuspend||game.LocalPlayer==null||
               game is PrologueMgr||game is NetMatchMgr||before<=hp.health||before<=0)return;
            if(game.LocalPlayer.HP==hp){
                chain=0;
                if(skill==6&&!spent&&hp.health<=0&&hp.ExtraLife<=0){
                    spent=true;
                    hp.health=1;
                }
            }else if(skill==5&&hit!=null&&!hit.IsDot&&!hit.IsGuarded()&&hit.Creator==game.LocalPlayer){
                float now=game.PlayTime;
                chain=now-lastContact>3?1:Math.Min(5,chain+1);
                lastContact=now;
            }
        }
        internal static void Strike(MoveController target,Affect_Damage hit,ref float amount){
            if(skill==0||amount<=0||hit.IsEvaded()||hit.IsGuarded()||hit.IsDot||
               !(target is MonsterController)||!Local(hit.Creator)||target.HP==null||!target.HP.IsAlive)return;
            bool staggered=false;
            if(skill==4){
                var art=target.GetComponent<BossArt>();
                staggered=(target.Status!=null&&target.Status.IsGroggy)||(art!=null&&art.ForgottenStaggered);
            }
            amount*=Multiplier(skill,game.PlayTime,retaliation,chain,lastContact,target.HP.NormalizedHP,staggered);
        }
        public static float Multiplier(int kind,float now,float end,int hits,float last,float hp,bool staggered){
            if(kind==2&&now<end)return 1.12f;
            if(kind==4&&staggered)return 1.08f;
            if(kind==5&&now-last<=3)return 1f+.01f*Math.Min(5,Math.Max(0,hits));
            if(kind==7&&hp>.9f)return 1.10f;
            return 1f;
        }
    }
}
