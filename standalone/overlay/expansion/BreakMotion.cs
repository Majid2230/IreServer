using UnityEngine;

namespace Ire
{
    // The white poise bar and the longer native groggy bar are independent.
    // A poise break knocks a boss out of its string without opening a fatality.
    public struct BreakMotion
    {
        float remaining,duration,grace;
        public bool Active {get{return remaining>0;}}
        public float Elapsed {get{return duration-remaining;}}
        public float Weight {
            get {
                if(!Active)return 0;
                float t=Mathf.Min(1,Mathf.Min((Elapsed+.02f)/.17f,remaining/.31f));
                return t*t*(3-2*t);
            }
        }
        // A hidden host's super-armour track must not lock the visible rig.
        // Credit actual force once, retaining the native heavy-hit advantage.
        // At high upgrade levels a small damage floor keeps a light weapon
        // relevant. No poison, blocked, zero-force or missed hit gets credit.
        public int Strike(ref float meter,float limit,float force,int hit,float fraction){
            if(Active || !(limit>0) || !(force>0))return 0;
            grace=2f;
            meter+=Mathf.Max(force,limit*Mathf.Clamp(fraction*4f,0,.14f));
            if(meter<limit)return 0;
            int strength=Mathf.Clamp(hit,1,3);
            meter=Residue(limit,strength);
            Start(strength);
            return strength;
        }
        public void Recover(ref float meter,float limit,float dt){
            Recover(ref meter,limit,dt,.065f);
        }
        public void Recover(ref float meter,float limit,float dt,float recovery){
            // Vanilla scales recovery with HP. The new million-HP bosses
            // otherwise erase entire strings between two attack windows.
            if(Active || meter<=0)return;
            float free=Mathf.Max(0,dt-grace);
            grace=Mathf.Max(0,grace-dt);
            meter=Mathf.Max(0,meter-free*limit*recovery);
        }
        public static float Residue(float limit,int step){
            return limit*(step==1?.4f:step==2?.2f:0);
        }
        public void Start(int strength){
            // Repeated hits in an opening must not restart the collapse.
            if(Active)return;
            duration=remaining=strength>=3?2.4f:strength==2?2.1f:1.8f;
        }
        public void Advance(float dt){
            remaining=Mathf.Max(0,remaining-dt);
        }
    }

    public sealed partial class BossArt
    {
        BreakMotion broken;
        float groggyWeight;

        static bool RematchMeter(MonsterController owner){
            if(owner==null || owner.MonsterIndex<183505 || owner.MonsterIndex>183593 ||
               GameMgr.game_data==null || EditionMap.RiftDepth(GameMgr.game_data.Index)<4)return false;
            var game=Attire.CurrentGame;
            return game is TimeCrackMgr || (game is GuildRaidMgr && GameMgr.game_data.Index==175508);
        }
        public static void DamageStatus(Status status,Affect_Damage damage,bool suspended,MonsterController owner){
            status.OnDamage(damage,suspended);
            var active=Encounter(owner);
            if(!suspended&&active!=null)active.TakeBlow(damage);
            else if(!suspended)ReturnEncounter.Interrupt(owner,damage);
            if(suspended || status.IsGroggy || status.MaxGroggy<=0 ||
               !(status.NormalizeGroggy>=1) || damage.Creator==null || (active==null && (!RematchMeter(owner)||damage.GetGroggyDamage()<=0f)))return;
            // In the original status method exact equality misses the > test.
            status.StartGroggy(damage.Creator);
        }
        public static void FreeGroggy(MoveController owner){
            // BossController.ReleaseGroggy ends this before its base call.
            // Ordinary monster hosts only unlock their transform there.
            if(Encounter(owner)!=null && owner.Status!=null && owner.Status.IsGroggy)
                owner.Status.EndGroggy();
        }
        public static int BreakStep(Status status,Affect_Damage damage,MonsterController owner){
            var art=Encounter(owner);
            if(art==null){
                float before=status.stability;
                int step=status.GetHitStep(damage);
                // Respect native super armour, blocked contacts and immunity.
                // Only an accepted hit that *advanced* the white bar to exact
                // equality missed the native strict-greater-than break.
                if(step!=0 || status.stability!=status.MaxStability || status.stability<=before ||
                   status.MaxStability<=0 || damage.IsGuarded() || damage.IsEvaded() || damage.IsDot ||
                   !RematchMeter(owner))return step;
                step=damage.GetHitStep();
                if(step>=1&&step<=3)status.stability=BreakMotion.Residue(status.MaxStability,step);
                return step;
            }
            if(art.gm==null || art.gm.IsSuspend || art.transition>0 ||
               status.IsGroggy || damage.IsGuarded() || damage.IsEvaded() ||
               damage.IsDot || owner.HP==null || owner.HP.maxHealth<=0)return 0;
            int strength=art.broken.Strike(ref status.stability,status.MaxStability,
                damage.GetStabilityDamage(),damage.GetHitStep(),damage.GetPhysicalDamage()/owner.HP.maxHealth);
            if(strength>0)art.BeginBreak(strength);
            // BossArt drives the recoil. The retired host should not play a
            // second hit clip, rotate the actor or reset its navigation.
            return 0;
        }
        void BeginBreak(int strength){
            if(casting)Leave(false);
            StopRoute();Hold(true);
            run=wind=follow=burst=ritual=strike=0;
            rest=stepLength=.32f;
            flinch=1;
            lastCry=age;
            Cue(3,.83f,.72f);
            UnityEngine.Debug.Log("[Ire] poise broken "+actor.MonsterIndex+" strength "+strength);
        }
        // The visible skeleton is independent of the host's animator. Drive
        // the actual jaw, front limbs and torso through impact, slump and rise.
        void Collapse(ref CombatPose pose,float weight){
            float recoil=broken.Active?Mathf.Sin(Mathf.Clamp01(broken.Elapsed/.24f)*Mathf.PI):0;
            float side=design%2==0?1:-1;
            bool low=design==2||design==3||design==7||design==9||design==11||design==15||
                     design==18||design==23||design==28;
            float pitch=(low?11:24)*weight-32*recoil;
            pose.shift=V(.092f*side*weight,-(low?.16f:.39f)*weight,-.18f*recoil+.08f*weight);
            pose.angles=V(pitch,side*(11*weight-21*recoil),-side*(14*weight+7*recoil));
            pose.head=V(15*weight-22*recoil,0,side*8*weight);
            pose.left=V(-21*weight,0,29*weight-36*recoil);
            pose.right=V(-12*weight,0,-24*weight+36*recoil);
            if(finish.HasProperty("_Emission")){
                Color flash=new Color(.88f,.76f,.56f,1)*recoil+new Color(.31f,.25f,.21f,1);
                finish.SetColor("_Emission",flash);
            }
        }
    }
}
