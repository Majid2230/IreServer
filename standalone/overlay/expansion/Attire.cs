using System;
using System.Collections.Generic;
using BMNet;

namespace Ire
{
    // The ordinary ward still counts every rarity. These additional traits
    // count Mythical and Chaos pieces in distinct slots of one named set.
    public static class Attire
    {
        const int Crucible=1,Bride=2,Crown=3,Stars=4,Deathly=5,Faint=6,Klaus=7;
        const int Executioner=3090600,Abyssal=3090601,Nightmare=3090602,Wanderer=3090603;
        const int Ash=8,Sun=9;
        const int TideRing=3090240,ForgeRing=3090250,ForgeNeck=3090251,ForgeWrist=3090252,
            ForgeMantle=3090253,ForgeShroud=3090254,EclipseRing=3090260,EclipseNeck=3090261,
            EclipseWrist=3090262,EclipseMantle=3090263,EclipseShroud=3090264,StarMantle=3090500,
            Pendant=3090540,BreakerRing=3090570,VoidNeck=3090571,DuskWrist=3090572;

        // Each row spans grades 16 through 30, with a stride of 40 per
        // armour slot. The two single helms are never part of a suit.
        static int Piece(int index,out int slot,out bool chaos){
            int grade=index%40, root=index-grade;
            slot=0;chaos=false;
            if(grade<16||grade>30)return 0;
            if(root==3026800)return Ash;
            if(root==3046800||root==3048800){chaos=root==3048800;return Sun;}
            int first,set;
            if(root>=3026400&&root<=3026560){first=3026400;set=Crucible;}
            else if(root>=3026600&&root<=3026760){first=3026600;set=Bride;}
            else if(root>=3046400&&root<=3046560){first=3046400;set=Crown;}
            else if(root>=3046600&&root<=3046760){first=3046600;set=Stars;}
            else if(root>=3048400&&root<=3048560){first=3048400;set=Crown;chaos=true;}
            else if(root>=3048600&&root<=3048760){first=3048600;set=Stars;chaos=true;}
            else if(root>=3130400&&root<=3130560){first=3130400;set=Faint;}
            else if(root>=3131200&&root<=3131360){first=3131200;set=Klaus;}
            else if(root>=3134560&&root<=3134720){first=3134560;set=Deathly;}
            else if(root>=3134960&&root<=3135120){first=3134960;set=Deathly;chaos=true;}
            else return 0;
            slot=(root-first)/40;
            return set;
        }

        public static string Description(int index){
            int slot;bool chaos;
            switch(Piece(index,out slot,out chaos)){
            case Crucible:return "2 pieces +15% stability. 5 pieces restore 8% stamina on a successful guard.";
            case Bride:return "2 pieces +9% max HP per potion. 5 pieces heal 3% HP on a perfect dodge, once every 8s.";
            case Crown:return "2 pieces +15% Night resist. 3 Chaos +10% Curse immunity. 5 pieces +12% damage to cursed foes.";
            case Stars:return "2 pieces +10% stamina recovery. 3 Chaos -6% skill cooldown. 5 pieces +10% damage for 3s after a perfect dodge.";
            case Deathly:return "2 pieces +10% knockdown. 3 Chaos +8% damage to foes below 25% HP. 5 pieces +15% damage to downed foes.";
            case Faint:return "2 pieces +6% dodge distance. 5 pieces +12% damage for 4s after a successful parry.";
            case Klaus:return "2 pieces +10% Force. 5 pieces +12% damage to stunned foes.";
            case Ash:return "Single helm. +9% Flame resistance and +5% Burst immunity.";
            case Sun:return chaos ? "Single helm. +12% Wind resistance and +8% Stun immunity." :
                "Single helm. +9% Wind resistance and +5% Stun immunity.";
            }
            switch(index){
            case Executioner:return "Boss Rush. Deal 12% more damage to bosses below 30% HP.";
            case Abyssal:return "Endless Abyss. Recover 2% HP on a kill, once every 3s.";
            case Nightmare:return "Nightmare. Perfect dodge grants 25% more status buildup for 4s.";
            case Wanderer:return "NG+ March. Elite and boss kills restore 20% stamina and grant 8% attack for 6s.";
            case TideRing:return "Physical Attack also boosts weapon elements. Tideglass cache. Salvage for 3 splinters.";
            case 3090530:case 3090560:return "Physical Attack also boosts weapon elements. Keeps the extra Night bonus. Legacy ring.";
            case ForgeRing:return "Physical Attack also boosts weapon elements. +5% damage to afflicted foes. Sunforge cache.";
            case ForgeNeck:return "Take 8% less direct damage below 30% HP. Sunforge cache. Salvage for 5 splinters.";
            case ForgeWrist:return "Critical hits add 10% more status buildup. Sunforge cache. Salvage for 5 splinters.";
            case ForgeMantle:return "Perfect dodges restore 6% stamina. Sunforge cache. Salvage for 9 shreds.";
            case ForgeShroud:return "Perfect dodges restore 10% stamina if below half stamina. Sunforge cache. Salvage for 9 shreds.";
            case EclipseRing:return "Physical Attack also boosts weapon elements. +8% damage to afflicted foes. Unsetting Sun only.";
            case EclipseNeck:return "Take 12% less direct damage below 30% HP. Unsetting Sun only. Salvage for 6 splinters.";
            case EclipseWrist:return "Critical hits add 15% more status buildup. Unsetting Sun only. Salvage for 6 splinters.";
            case EclipseMantle:return "Perfect dodges restore 9% stamina. Unsetting Sun only. Salvage for 12 shreds.";
            case EclipseShroud:return "Perfect dodges restore 15% stamina if below half stamina. Unsetting Sun only. Salvage for 12 shreds.";
            case StarMantle:return "Perfect dodges restore 6% stamina and grant +6% damage for 2s. Unsetting Sun only.";
            case Pendant:return "Take 9% less direct damage below half HP. Unsetting Sun only. Salvage for 6 splinters.";
            case BreakerRing:return "Physical Attack also boosts weapon elements. +8% damage to downed foes. Kerr or 100 Broken Seals.";
            case VoidNeck:return "Take 6% less direct damage below 40% HP. Kerr or 100 Broken Seals.";
            case DuskWrist:return "Critical hits add 18% more status buildup below half stamina. Kerr or 100 Broken Seals.";
            default:return null;
            }
        }

        // Local value type so inventory comparisons never replace combat state.
        // The five bits for a set correspond to head, chest, legs, hands, feet.
        internal struct Outfit
        {
            long pieces,apex;
            int head,ring,neck,wrist,cape;
            internal void Wear(int id){
                int slot;bool chaos;
                int family=Piece(id,out slot,out chaos);
                if(family>0&&family<=Klaus){
                    long bit=1L<<(5*(family-1)+slot);
                    pieces|=bit;
                    if(chaos)apex|=bit;
                }else if(family==Sun||family==Ash)head=chaos?-family:family;
                else switch(id){
                case Executioner:case ForgeRing:case EclipseRing:case BreakerRing:
                case TideRing:case 3090530:case 3090560:ring=id;break;
                case Abyssal:case ForgeNeck:case EclipseNeck:case Pendant:case VoidNeck:neck=id;break;
                case Nightmare:case ForgeWrist:case EclipseWrist:case DuskWrist:wrist=id;break;
                case Wanderer:case ForgeMantle:case ForgeShroud:case EclipseMantle:
                case EclipseShroud:case StarMantle:cape=id;break;
                }
            }
            internal static Outfit From(List<InventoryData> items){
                Outfit v=new Outfit();
                if(items!=null)foreach(var it in items)if(it!=null)v.Wear(it.item_index);
                return v;
            }
            internal int Count(int set,bool top){
                int mask=(int)(((top?apex:pieces)>>(5*(set-1)))&31L),n=0;
                while(mask!=0){mask&=mask-1;n++;}
                return n;
            }
            bool Pair(int set){return Count(set,false)>=2;}
            bool Trio(int set){return Count(set,true)>=3;}
            bool Full(int set){return Count(set,false)==5;}
            // Test once at the run boundary. Most outfits cannot scale a strike.
            internal bool ModifiesStrike {get{
                return ring==Executioner||cape==Wanderer||ring==ForgeRing||ring==EclipseRing||ring==BreakerRing||cape==StarMantle||
                    Full(Crown)||Full(Stars)||Trio(Deathly)||Full(Deathly)||Full(Faint)||Full(Klaus);
            }}
            internal bool ObserveDodge {get{return wrist==Nightmare||cape!=0||Full(Bride)||Full(Stars);}}
            internal bool ParryBonus {get{return Full(Faint);}}
            internal float TrialStrike(bool boss,float life,float lastKill){
                return (ring==Executioner&&boss&&life<.30f?.12f:0)+(cape==Wanderer&&lastKill<6?.08f:0);
            }
            internal float TrialBuild(float sinceDodge){return wrist==Nightmare&&sinceDodge<4?1.25f:1f;}
            internal bool Harvest {get{return neck==Abyssal;}}
            internal bool Travel {get{return cape==Wanderer;}}
            internal int Ring {get{return ring;}}

            // All permanent increases enter before GetSkillsAbility to share
            // the normal cap with fixed, rerolled and socketed skill points.
            internal void Skills(Dictionary<SkillType,int> points){
                if(Pair(Crucible))Add(points,SkillType.AddStability,30);
                if(Pair(Bride))Add(points,SkillType.AddRecoveryHP,30);
                if(Pair(Crown))Add(points,SkillType.AddDarknessResist,50);
                if(Pair(Stars))Add(points,SkillType.AddRecoveryST,10);
                if(Pair(Deathly))Add(points,SkillType.AddGroggyPower,10);
                if(Pair(Faint))Add(points,SkillType.AddEvadeDistance,20);
                if(Pair(Klaus))Add(points,SkillType.AddForce,20);
                if(Trio(Crown))Add(points,SkillType.AddWeakImmune,10);
                if(Trio(Stars))Add(points,SkillType.DecSpecialAttackCoolTime,20);
                if(head==Ash)Add(points,SkillType.AddFireResist,30);
                if(head==Ash)Add(points,SkillType.AddExplosionImmune,5);
                if(head==Sun||head==-Sun){
                    Add(points,SkillType.AddWindResist,head<0?40:30);
                    Add(points,SkillType.AddStunImmune,head<0?8:5);
                }
            }
            internal float Incoming(float life){
                if(neck==ForgeNeck&&life<.30f)return .92f;
                if(neck==EclipseNeck&&life<.30f)return .88f;
                if(neck==VoidNeck&&life<.40f)return .94f;
                if(neck==Pendant&&life<.50f)return .91f;
                return 1f;
            }
            internal float Build(bool critical,float stamina){
                if(!critical)return 1f;
                if(wrist==ForgeWrist)return 1.10f;
                if(wrist==EclipseWrist)return 1.15f;
                if(wrist==DuskWrist&&stamina<.50f)return 1.18f;
                return 1f;
            }
            internal float DodgeStamina(float stamina){
                if(cape==ForgeMantle||cape==StarMantle)return .06f;
                if(cape==EclipseMantle)return .09f;
                if(stamina<.5f){
                    if(cape==ForgeShroud)return .10f;
                    if(cape==EclipseShroud)return .15f;
                }
                return 0;
            }
            internal float DodgeHealing(float now,ref float next){
                if(!Full(Bride)||now<next)return 0;
                next=now+8;
                return .03f;
            }
            internal float GuardStamina(bool guard,int level){
                return guard&&level<=0&&Full(Crucible)?.08f:0;
            }
            internal float Outgoing(float life,bool afflicted,bool cursed,bool stunned,bool down,float sinceDodge,float sinceParry){
                int percent=0;
                if(afflicted)percent+=ring==ForgeRing?5:ring==EclipseRing?8:0;
                if(down&&ring==BreakerRing)percent+=8;
                if(cursed&&Full(Crown))percent+=12;
                if(sinceDodge<3&&Full(Stars))percent+=10;
                if(sinceDodge<2&&cape==StarMantle)percent+=6;
                if(life<.25f&&Trio(Deathly))percent+=8;
                if(down&&Full(Deathly))percent+=15;
                if(sinceParry<4&&Full(Faint))percent+=12;
                if(stunned&&Full(Klaus))percent+=12;
                return 1f+percent*.01f;
            }
        }
        internal static string Worn(int index,List<InventoryData> items){
            int slot;bool chaos;
            int set=Piece(index,out slot,out chaos);
            if(set<=0||set>Klaus)return null;
            var outfit=Outfit.From(items);
            string text="Mythical or Chaos worn    "+outfit.Count(set,false)+" / 5";
            if(set==Stars||set==Crown||set==Deathly)
                text+="      Chaos worn    "+outfit.Count(set,true)+" / 5";
            return text;
        }

        static void Add(Dictionary<SkillType,int> points,SkillType key,int n){
            int previous;
            points.TryGetValue(key,out previous);
            points[key]=previous+n;
        }
        public static void Adapt(List<InventoryData> items,Dictionary<SkillType,int> skills){
            if(items==null||skills==null)return;
            var outfit=Outfit.From(items);
            outfit.Skills(skills);
            if(outfit.Ring==0||outfit.Ring==Executioner)return;
            var mgr=SystemDataMgr.Instance.ItemMgr;
            var ring=mgr.Find(outfit.Ring,true);
            if(ring==null||ring.Lookup==null||ring.Lookup.SkillPoints==null)return;
            int points=0;
            foreach(var fixedLine in ring.Lookup.SkillPoints)
                if(fixedLine!=null&&fixedLine.Type==SkillType.AddAttackPower)points+=fixedLine.Value;
            if(points<=0)return;
            foreach(var it in items){
                if(it==null)continue;
                var w=mgr.Find(it.item_index,true);
                if(w==null||w.Category!=ItemCategory.Weapon||w.Ability==null)continue;
                int a=PowerMap.Active(it.item_index)?PowerMap.Primary(it.item_index):(int)w.Ability.ElementType;
                int b=PowerMap.Secondary(it.item_index);
                if(a>=0&&a<4)Add(skills,(SkillType)(7+a),points);
                if(b>=0&&b<4&&b!=a)Add(skills,(SkillType)(7+b),points);
                return;
            }
        }

        // One combat snapshot per run. Never read from an inventory preview,
        // another player, a suspended scene or a network match.
        static GameMgr game;
        // Begin is called from GameMgr.Start on every run. Unity invalidates
        // destroyed objects. Fall back to the original lookup during scene setup.
        internal static GameMgr CurrentGame {
            get {return game!=null&&game.isActiveAndEnabled?game:Util.GetGameManager();}
        }
        static Outfit worn;
        static bool modifiesStrike;
        static float elapsed,dodgeTime,parryTime,healReady,harvestReady,eliteTime;
        internal static void Begin(GameMgr gm){
            game=gm;
            worn=new Outfit();
            modifiesStrike=false;
            dodgeTime=parryTime=eliteTime=-100;harvestReady=0;
            elapsed=healReady=0;
            if(gm==null||gm is NetMatchMgr||gm is PrologueMgr||Player.Instance.InvenMgr==null)return;
            worn=Outfit.From(Player.Instance.InvenMgr.GetEquippedItems());
            modifiesStrike=worn.ModifiesStrike;
            if(worn.ObserveDodge)CombatView.Enter(gm);
        }
        // GameMgr.PlayTime advances in whole seconds. Count only playable
        // frames so a late-in-the-second dodge still earns the full window.
        internal static void Advance(GameMgr gm,float dt){
            if(gm==game&&gm.isActiveAndEnabled&&!gm.IsSuspend)elapsed+=dt;
        }
        static bool Local(MoveController hero){
            return game!=null&&game.isActiveAndEnabled&&!(game is NetMatchMgr)&&!(game is PrologueMgr)&&!game.IsSuspend&&
                   hero!=null&&hero==game.LocalPlayer&&!hero.IsNetPlayer()&&hero.HP!=null&&hero.HP.IsAlive;
        }
        static void Restore(PlayerController hero,float amount){
            var st=hero.Stamina;
            if(st!=null&&amount>0)st.stamina=Math.Min(st.maxStamina,st.stamina+amount*st.maxStamina);
        }
        internal static bool Observe(PlayerController hero){return worn.ObserveDodge&&Local(hero);}
        internal static void Dodge(PlayerController hero){
            if(!Observe(hero))return;
            dodgeTime=elapsed;
            if(hero.HP.health<hero.HP.maxHealth){
                float heal=worn.DodgeHealing(dodgeTime,ref healReady);
                if(heal>0)hero.HP.AddHP(hero.HP.maxHealth*heal);
            }
            if(hero.Stamina!=null)Restore(hero,worn.DodgeStamina(hero.Stamina.NormalizedST));
        }
        public static bool Parry(bool success,PlayerController hero){
            if(success&&worn.ParryBonus&&Local(hero))parryTime=elapsed;
            return success;
        }
        public static Affect_Damage Fallen(MonsterController foe,Affect_Damage cause){
            if(foe==null)return cause;
            var hero=cause==null||cause is Affect_KillMySelf?null:cause.Creator as PlayerController;
            bool credited=hero!=null&&Local(hero);
            if(credited){
                if(worn.Harvest&&elapsed>=harvestReady&&hero.HP.NormalizedHP<1){
                    hero.HP.AddHP(hero.HP.maxHealth*.02f);
                    harvestReady=elapsed+3;
                }
                if(worn.Travel&&Elite(foe)){
                    Restore(hero,.20f);
                    eliteTime=elapsed;
                }
            }
            if(Gauntlet.Fighting())TrialArena.Death(foe,credited);
            return cause;
        }
        static bool Elite(MonsterController foe){
            if(foe is BossController)return true;
            if(foe.MonsterIndex<=0)return false;
            var row=SystemDataMgr.Instance.MonsterMgr.Find(foe.MonsterIndex);
            return row!=null&&row.Resource!=null&&!row.Resource.StartsWith("Normal/");
        }
        public static void Buildup(MoveController who,MoveController target,float[] power,bool isCritical){
            if(power==null||!(target is MonsterController)||!Local(who))return;
            var hero=game.LocalPlayer;
            float factor=worn.Build(isCritical,hero.Stamina==null?1:hero.Stamina.NormalizedST)*worn.TrialBuild(elapsed-dodgeTime);
            if(factor!=1)for(int i=0;i<power.Length;i++)power[i]*=factor;
        }
        internal static void Resolve(PlayerController hero,MonsterController foe,Affect_Damage hit,ref float damage){
            // ForgottenEffects already filtered remote, evaded and periodic hits.
            if((foe!=null&&!modifiesStrike)||!Local(hero))return;
            if(foe==null){
                if(hit.IsGuarded())Restore(hero,worn.GuardStamina(true,hit.GetGuardLevel()));
                if(damage>0)damage*=worn.Incoming(hero.HP.NormalizedHP);
                return;
            }
            if(hit.IsGuarded()||damage<=0||BossArt.PhaseGuard(foe))return;
            var s=foe.Status;
            bool cursed=s!=null&&s.IsAbnormalActivate(AbnormalType.Weak);
            bool stunned=s!=null&&s.IsAbnormalActivate(AbnormalType.Stun);
            bool afflicted=cursed||stunned||(s!=null&&(s.IsAbnormalActivate(AbnormalType.Poison)||
                                                      s.IsAbnormalActivate(AbnormalType.Explosion)));
            damage*=worn.Outgoing(foe.HP.NormalizedHP,afflicted,cursed,stunned,s!=null&&s.IsGroggy,
                                  elapsed-dodgeTime,elapsed-parryTime)
                    +worn.TrialStrike(worn.Ring==Executioner&&foe is BossController,foe.HP.NormalizedHP,elapsed-eliteTime);
        }
    }
}
