using UnityEngine;

namespace Ire
{
    public static class BridgeFights
    {
        // Both HUD hooks can fire. One owner per scene prevents a repeated
        // title refresh, revive or Retry from stacking damage indefinitely.
        public static void Start(DespairHUD hud){
            var data=GameMgr.game_data;
            if(hud==null||data==null||data.QuestLevel<6||data.QuestLevel>8)return;
            int floor=data.Index-270000;
            if(!(floor>=11&&floor<=18||floor==20||floor>=41&&floor<=48))return;
            if(hud.GetComponent<BridgeTrap>()!=null)return;
            var trap=hud.gameObject.AddComponent<BridgeTrap>();
            trap.floor=floor;trap.league=data.QuestLevel;
            if(floor==20){
                var guard=GameObject.Find("NormalMobMother2");
                if(guard!=null)LinkPair(trap.league,floor,guard.GetComponent<Mother>());
            }
        }
        // Scene 155 normally releases the second fighter only after the first
        // dies. Use the very same one-shot spawner for the native help event.
        // A lethal opening blow skips help, so keep the death path intact.
        // The key and quest completion callbacks remain entirely native.
        internal static void LinkPair(int league,int floor,Mother guard){
            if(league<6||league>8||floor!=20||guard==null||guard.is_key||
               guard.OnHelpCutscene>=0||guard.OnHelpFriend!=null&&guard.OnHelpFriend.Length!=0||
               guard.OnDieFriend==null||guard.OnDieFriend.Length!=1)return;
            var action=guard.OnDieFriend[0];
            var key=action.component as Mother;
            if(key==null||!key.is_key||key.name!="KeyMother1"||action.method!="InAttack"||
               key.InAttackCutscene>=0||key.respawn_count!=0)return;
            guard.help_per=.8f;
            guard.OnHelpFriend=guard.OnDieFriend;
        }
    }

    public sealed class BridgeTrap:MonoBehaviour
    {
        internal int league,floor;
        DespairMgr game;
        MonsterController caster,partner;
        LineRenderer boundary,signal;
        Material glow;
        int cycle;
        float cooldown=3.75f;
        bool pending;
        BeatClock clock;
        StrikeZone shape;
        const int N=48;
        static bool Active(MonsterController enemy){
            return enemy!=null&&enemy.isActiveAndEnabled&&enemy.HP!=null&&enemy.HP.IsAlive&&
                enemy.DetectDistance>0&&enemy.Status!=null&&!enemy.Status.IsGroggy&&
                !enemy.Status.IsAbnormalActivate(AbnormalType.Stun)&&
                !enemy.Status.IsAbnormalActivate(AbnormalType.Explosion)&&!enemy.IsFalling&&
                !enemy.IsPartAttacking&&!enemy.IsBackAttacking;
        }
        bool Lock(PlayerController hero){
            caster=partner=null;
            int start=300000+(league-1)*10000+10*floor;
            float nearest=121;
            foreach(var m in game.Enemies){
                if(!Active(m)||m.MonsterIndex<start||m.MonsterIndex>start+6)continue;
                float distance=(hero.CachedTransform.position-m.CachedTransform.position).sqrMagnitude;
                if(floor==20){
                    if(m.MonsterIndex==start+5)caster=m;
                    if(m.MonsterIndex==start+6)partner=m;
                }else if(distance<nearest){nearest=distance;caster=m;}
            }
            if(caster==null||floor==20&&partner==null)return false;
            var target=partner==null?hero.CachedTransform.position:partner.CachedTransform.position;
            shape=BridgePatterns.Trap(league,floor,cycle++,Util.GetGroundContact(caster.CachedTransform.position),
                                      Util.GetGroundContact(target));
            if(shape.Lane&&shape.radius<1.3f)return false;
            if(glow==null){
                glow=CombatView.Glow();
                if(glow==null){enabled=false;return false;}
                // Use the world layer. DespairHUD is on the 2D menu camera.
                boundary=CombatView.Ribbon(transform,glow,N+1,.094f,Color.white);
                signal=CombatView.Ribbon(transform,glow,N+1,.048f,Color.white);
                boundary.gameObject.layer=signal.gameObject.layer=caster.gameObject.layer;
                boundary.useWorldSpace=signal.useWorldSpace=true;
            }
            clock=new BeatClock();pending=true;
            Paint(0);
            return true;
        }
        void Paint(float t){
            var heat=Color.Lerp(new Color(.91f,.16f,.035f,1),new Color(1,.83f,.18f,1),t);
            var lift=Vector3.up*.106f;
            boundary.enabled=signal.enabled=true;
            boundary.SetColors(heat,heat);signal.SetColors(heat,heat);
            boundary.SetWidth(.08f+t*.075f,.08f+t*.075f);
            // The outer edge stays still. A traveling sweep shows time to
            // impact. A ring always retains a distinct edge on its safe side.
            for(int i=0;i<=N;i++){
                float u=i/(float)N;
                Vector3 a,b;
                if(shape.Lane){
                    float k=u*4;
                    a=k<1?shape.Point(k,0):k<2?shape.Point(1,k-1):
                        k<3?shape.Point(3-k,1):shape.Point(0,4-k);
                    b=shape.Point(t,u);
                }else{
                    a=shape.Point(u,1);
                    b=shape.Point(u,shape.inner>0?0:1-t);
                }
                boundary.SetPosition(i,a+lift);
                signal.SetPosition(i,b+lift);
            }
        }
        void Clear(){
            if(boundary!=null)boundary.enabled=false;
            if(signal!=null)signal.enabled=false;
            caster=partner=null;pending=false;
            cooldown=floor==20?5.3f:floor>40?3.84f:5.65f;
        }
        void LateUpdate(){
            if(game==null)game=Util.GetGameManager() as DespairMgr;
            if(game==null||game.LocalPlayer==null||game.Enemies==null)return;
            var hero=game.LocalPlayer;
            if(hero.HP==null||!hero.HP.IsAlive||game.CurProcess==GameMgr.GameProcess.End){
                Clear();return;
            }
            if(game.IsSuspend||Time.deltaTime<=0)return;
            float dt=Mathf.Min(Time.deltaTime,.12f);
            if(!pending){
                cooldown-=dt;
                if(cooldown<=0&&!Lock(hero))cooldown=.35f;
                return;
            }
            if(!Active(caster)||floor==20&&!Active(partner)){Clear();return;}
            float wind=floor>40?1.29f:1.62f;
            var state=clock.Advance(dt,wind,Camera.main!=null&&boundary.isVisible);
            if(state==BeatClock.Event.Cancel){Clear();return;}
            Paint(Mathf.Clamp01(clock.Time/wind));
            if(state==BeatClock.Event.Land){
                Vector3 feet=hero.CachedTransform.position;
                if(shape.Contains(feet))BossArt.FloorHit(caster,hero,feet-caster.CachedTransform.position,
                    floor==20?2580:2340,game.GetComponent<CombatView>());
            }
            if(clock.Time>=wind+.21f)Clear();
        }
        void OnDisable(){Clear();}
        void OnDestroy(){if(glow!=null)Destroy(glow);}
    }

    public sealed partial class BossArt
    {
        // These pieces are part of the moving torso mesh, not new damaging
        // sockets. They do not change the tested reach of hands and weapons.
        void BridgeCrest(int node){
            if(actor==null)return;
            int style=BridgePatterns.Keeper(actor.MonsterIndex);
            if(style==1&&node==0){
                // Wakekeeper. The raised keel of an overturned funeral boat
                // is suspended in a double frame along the rim of the bell.
                for(int s=-1;s<=1;s+=2){
                    for(int k=0;k<3;k++){
                        Vector3 foot=V(s*(.48f-k*.11f),.23f,-.24f+k*.19f);
                        Sinew(Rust,foot,foot+V(s*.45f,.35f,0),V(s*.31f,.61f,0),.047f);
                    }
                    Vector3 prow=V(s*.92f,.95f,0);
                    Sinew(Bone,V(0,.54f,0),V(s*.72f,.47f,0),prow,.11f);
                    Rag(Enamel,prow,prow+V(s*.16f,-.64f,-.19f),.146f);
                    Wire(Rust,prow,prow-Y*.43f,.018f);
                    Bell(prow-Y*.48f,.125f,true);
                }
                TideSkull(Y*.703f,.183f);
            }else if(style==2&&node==1){
                // Seven nails pin a torn mantle to the saint's iron back.
                for(int k=-3;k<=3;k++){
                    Vector3 a=V(k*.139f,.39f,-.39f),b=V(k*.354f,1.59f-.085f*Mathf.Abs(k),-.46f);
                    Cast(k==0?Blood:Steel,a,b,.020f,.065f);
                    Cast(Rust,b,b+.062f*Y,.127f,.135f);
                    Jewel(Hot,b+.059f*Z,.051f);
                    if(k%2!=0)Rag(Blood,b,b+V(k*.068f,-.91f,-.19f),.19f);
                }
                Wire(Rim,V(-.89f,.87f,-.49f),V(.89f,.87f,-.49f),.076f);
            }else if(style==3&&node==1){
                // A split portcullis frames the last remaining face.
                for(int s=-1;s<=1;s+=2){
                    Vector3 a=V(s*.53f,-.63f,-.29f),b=a+Y*1.74f;
                    Wire(Shell,a,b,.106f);
                    Sinew(Bone,b,b+V(-s*.14f,.28f,0),V(s*.09f,1.42f,-.29f),.083f);
                    for(int i=1;i<=3;i++){
                        var tip=b+V(-s*.121f*i,.214f,0);
                        Prism(i==1?Rust:Steel,tip,tip-Y*(.33f-.053f*i),.056f,.084f);
                        Jewel(Hot,tip+.05f*Z,.044f);
                    }
                    for(int j=0;j<4;j++){
                        Vector3 p=a+Y*(.35f+j*.35f);
                        Sinew(Leather,p,p+V(.29f*s,.21f,0),p+V(.72f*s,-.17f,.14f),.054f);
                        Rag(Cloth,p+X*.26f*s,p+V(.58f*s,-.43f,-.063f),.167f);
                    }
                }
            }
        }
    }
}
