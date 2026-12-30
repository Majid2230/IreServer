using UnityEngine;
using System.Collections.Generic;

namespace Ire {
    // Lives with the native Challenge observer. Key mothers, exits, potions
    // and the single extra life remain under NormalQuestMgr's control.
    public sealed class TrialArena : MonoBehaviour {
        static TrialArena current;
        static readonly Color amber=new Color(1,.62f,.17f,.95f), safe=new Color(.29f,.92f,.87f,.97f),
            red=new Color(1,.21f,.12f,.97f), blue=new Color(.55f,.7f,1,.96f);
        const float Tau=6.2831853f;
        Trial rules;
        int mode,floor,life,power,weak,strong,meter,status,count,extra,reinforcements;
        int[] leaders;
        bool legacy,started,found,spawnedExtra,finished,claimed,knightWave,outside;
        float age,local,nextWave,nextMark=2,nextHeal,shield,impact=-30,lastTrap=-30,refugeAt=12,
              summonAt,courierAt,corpseReady,bloodAt,grace;
        System.Random rng;
        GameMgr gm;
        PlayerController hero;
        Material ink;
        MonsterController held,asleep,healer,courier,third,first,second;
        TrialRules state=new TrialRules();
        readonly List<MonsterController> adds=new List<MonsterController>();
        readonly Dictionary<int,GameObject> prefabs=new Dictionary<int,GameObject>();
        readonly HashSet<int> failed=new HashSet<int>();
        readonly List<Field> marks=new List<Field>();
        LineRenderer circle,pursuer,bond,hoard,link,relay,trail;
        Vector3 center,blade,destination;
        string message="";
        float showUntil;
        bool Has(Trial v){return (rules&v)!=0;}
        internal static bool Dormant(MonsterController actor){
            return current!=null&&current.asleep==actor;
        }
        static bool Ready {get{return current!=null&&Gauntlet.Fighting();}}
        internal static bool Caught {get{return Ready&&current.claimed;}}
        int Number(string[] data,int i){return int.Parse(data[i]);}
        internal void Setup(string[] data){
            current=this;
            mode=Number(data,1);floor=Number(data,7);life=Number(data,12);power=Number(data,13);
            rules=(Trial)Number(data,22);rng=new System.Random(Number(data,23));
            weak=Number(data,29);strong=Number(data,30);meter=Number(data,31);
            status=Number(data,32);count=Number(data,33);extra=Number(data,34);
            legacy=Number(data,41)>0;
            var ids=data[35].Split(',');
            leaders=new int[ids.Length];
            for(int i=0;i<ids.Length;i++)leaders[i]=int.Parse(ids[i]);
            if(Number(data,28)==0)rules&=~Trial.Courier;
            if(Has(Trial.Ward))shield=life*.075f;
        }
        static bool Live(MonsterController a){
            return a!=null&&a.isActiveAndEnabled&&a.HP!=null&&a.HP.IsAlive;
        }
        bool Leader(MonsterController a){
            if(a==null||a is ComradeController)return false;
            for(int i=0;i<leaders.Length;i++)if(leaders[i]==a.MonsterIndex)return true;
            return false;
        }
        internal static void Scale(MonsterController actor){
            if(Ready)current.Tune(actor);
        }
        void Tune(MonsterController a){
            if(a.Ability==null||a.HP==null)return;
            int id=a.MonsterIndex;
            bool mirror=a is ComradeController;
            if(mirror&&!Has(Trial.Mirrors))return;
            if(!mirror&&!(id>=182100&&id<182720||id>=184010&&id<184625||id==181014))return;
            var b=a.Ability;
            if(legacy){
                a.HP.health=a.HP.maxHealth=a.HP.maxHealth*(life*.01f);
                b.AttackPower*=power*.01f;b.ElementPower*=power*.01f;
                return;
            }
            bool pack=mode==1&&floor%5!=0;
            bool boss=!pack&&(Leader(a)||Has(Trial.Assault)&&id==extra);
            bool elite=mirror||!boss&&(id==184022||id==184052||id==184162||id==184012);
            float share=boss?1f/count:elite?.115f:pack?.075f:.032f;
            float force=boss?1f:elite?.68f:pack?.51f:.405f;
            float ward=boss?1f:elite?.77f:.58f;
            a.HP.health=a.HP.maxHealth=Mathf.Round(life*share);
            float phys=b.AttackPower,elem=b.ElementPower;
            float ratio=phys+elem>0?phys/(phys+elem):1;
            float budget=power*force;
            // The Bride has four light hits in a swing. Dust's bite is physical.
            if(id==182482||id==184282)budget*=1.15f;
            if(id==184142)ratio=1;
            b.AttackPower=budget*ratio;b.ElementPower=budget*(1-ratio);
            b.CriticalRate=Mathf.Min(b.CriticalRate,600+floor*45);
            b.AbnormalPower=Mathf.Min(b.AbnormalPower,budget*.20f);
            float min=Mathf.Min(b.DefensePower,Mathf.Min(Mathf.Min(b.FireResist,b.WindResist),Mathf.Min(b.ElectronicResist,b.DarknessResist)));
            float max=Mathf.Max(b.DefensePower,Mathf.Max(Mathf.Max(b.FireResist,b.WindResist),Mathf.Max(b.ElectronicResist,b.DarknessResist)));
            b.DefensePower=TrialRules.Scale(b.DefensePower,min,max,weak,strong)*ward;
            b.FireResist=TrialRules.Scale(b.FireResist,min,max,weak,strong)*ward;
            b.WindResist=TrialRules.Scale(b.WindResist,min,max,weak,strong)*ward;
            b.ElectronicResist=TrialRules.Scale(b.ElectronicResist,min,max,weak,strong)*ward;
            b.DarknessResist=TrialRules.Scale(b.DarknessResist,min,max,weak,strong)*ward;
            if(a.Status==null)return;
            b.Stability=Mathf.RoundToInt(meter*(boss?(count>1?.77f:1f):elite?.43f:.17f));
            a.Status.MaxStability=b.Stability;
            a.Status.MaxDecStabilityPerSec=b.Stability*.082f;
            if(a.Status.MaxGroggy>0)a.Status.MaxGroggy=a.HP.maxHealth*(boss?.55f:.32f);
            var poison=a.Status.GetAbnormal(AbnormalType.Poison);
            var stun=a.Status.GetAbnormal(AbnormalType.Stun);
            var curse=a.Status.GetAbnormal(AbnormalType.Weak);
            var burst=a.Status.GetAbnormal(AbnormalType.Explosion);
            var values=new[]{poison,stun,curse,burst};
            float least=float.MaxValue;
            foreach(var x in values)if(x!=null&&x.maxValue>0)least=Mathf.Min(least,x.maxValue);
            foreach(var x in values)if(x!=null&&x.maxValue>0)
                x.maxValue=status*(x.maxValue<=least?1:2.2f)*(boss?1f:elite?.4f:.1f);
        }

        // This runs immediately after native HP subtraction, before the
        // death branch, even for DOT. Never revive a corpse by polling it.
        internal static void Impact(HP hp,Affect_Damage hit,float before){
            if(!Ready||current.legacy||current.gm==null||current.hero==null||current.finished)return;
            current.Hit(hp,hit,before);
        }
        void Hit(HP hp,Affect_Damage hit,float before){
            if(hp==hero.HP){
                var attacker=hit.Creator as MonsterController;
                if(attacker!=null){
                    float delta=before-hp.health;
                    hp.health=before-TrialRules.Damage(delta,hp.maxHealth,floor,age-impact);
                    impact=age;
                }
                return;
            }
            if(!Has(Trial.Immortal|Trial.Swarm|Trial.Ward|Trial.Assault))return;
            var mob=hp.GetComponent<MonsterController>();
            if(!Leader(mob))return;
            if(shield>0){
                float blocked=Mathf.Min(before-hp.health,shield);
                hp.health+=blocked;shield-=blocked;
                if(shield<=0)Note("Ward broken");
            }
            if(hp.health>0)return;
            if(Has(Trial.Swarm)&&local<90){hp.health=1;return;}
            if(Has(Trial.Assault)&&((!spawnedExtra&&local<20)||Live(third))){hp.health=1;return;}
            if(!Has(Trial.Immortal))return;
            if(held!=null&&state.Expired(local))RestorePair();
            // If a scripted or environmental death has already claimed the
            // other boss, there is no second target to finish.
            if(held==null&&!Live(mob==first?second:first))return;
            if(state.Lethal(mob.GetInstanceID(),local)==1){
                hp.health=1;
                if(held==null){held=mob;Note("Finish the other within 10s");}
            }else{
                var mate=held;held=null;
                if(asleep==mate)Wake();
                if(Live(mate))mate.HP.OnDie(hit);
            }
        }
        void RestorePair(){
            if(Live(held))held.HP.AddHP(held.HP.maxHealth*.30f);
            held=null;Note("Bond restored");
        }
        internal static void Death(MonsterController foe,bool scored){
            if(!Ready||current.legacy||!current.started||current.finished)return;
            var a=current;
            if(foe==a.courier&&scored){a.claimed=true;a.courier=null;a.Note("Courier caught   +2 Refined Amber");}
            if(foe==a.third)a.third=null;
            if(foe==a.healer)a.healer=null;
            if(foe==a.asleep)a.Wake();
            if(foe==a.first)a.first=null;
            if(foe==a.second)a.second=null;
            if(scored&&a.Has(Trial.Blood)&&a.hero!=null&&a.hero.HP.IsAlive)
                a.hero.HP.AddHP(a.hero.HP.maxHealth*.065f);
            if(a.Has(Trial.Volatile)&&a.age>=a.corpseReady){
                a.corpseReady=a.age+.55f;
                a.Mark(foe.CachedTransform.position,1.9f,1.25f,.38f,0,0);
            }
        }
        void Note(string value){message=value;showUntil=age+2;}
        static Vector3 Feet(MoveController m){return m.CachedTransform.position;}
        static float Dist(Vector3 p,Vector3 q){p.y=q.y;return (p-q).magnitude;}
        static Vector3 Dir(float a){return new Vector3(Mathf.Cos(a),0,Mathf.Sin(a));}
        static Vector3 Walkable(Vector3 target,Vector3 fallback){
            NavMeshHit h;
            if(NavMesh.SamplePosition(target,out h,1.7f,-1)&&Mathf.Abs(h.position.y-fallback.y)<1.4f){
                NavMeshHit edge;
                // The stripped Android player only retains SamplePosition.
                // Sample the whole segment to exclude ledges and gaps.
                for(int i=1;i<9;i++){
                    var test=fallback+(h.position-fallback)*(i/9f);
                    if(!NavMesh.SamplePosition(test,out edge,.55f,-1)||Dist(test,edge.position)>.31f)return fallback;
                }
                return h.position;
            }
            return fallback;
        }
        LineRenderer Line(int n,Color c,float width){
            if(ink==null)return null;
            var l=CombatView.Ribbon(transform,ink,n,width,c);
            l.useWorldSpace=true;l.enabled=false;
            return l;
        }
        static void Ring(LineRenderer l,Vector3 center,float radius,Color c){
            if(l==null)return;
            l.enabled=true;l.SetColors(c,c);center.y+=.135f;
            for(int i=0;i<=32;i++)l.SetPosition(i,center+Dir(i*Tau/32)*radius);
        }
        static void Path(LineRenderer l,Vector3 a,Vector3 b,Color c,float width){
            if(l==null)return;
            l.SetColors(c,c);l.SetWidth(width,width);l.enabled=true;
            l.SetPosition(0,a+Vector3.up*.15f);l.SetPosition(1,b+Vector3.up*.15f);
        }
        sealed class Field{
            internal LineRenderer line;
            internal float start,end,radius,seen,angle;
            internal int kind;
            internal Vector3 center;
        }
        void Mark(Vector3 at,float radius,float delay,float duration,int kind,float angle){
            if(ink==null)return;
            Field m=null;
            for(int i=0;i<marks.Count;i++)if(marks[i].end<=age&&marks[i].kind==kind){m=marks[i];break;}
            if(m==null){
                if(marks.Count>=12)return;
                m=new Field{line=Line(kind==0?33:2,red,.12f)};
                marks.Add(m);
            }
            m.start=age+delay;m.end=m.start+duration;m.center=at;m.radius=radius;
            m.angle=angle;m.seen=0;m.kind=kind;
        }
        static void Hide(LineRenderer line){if(line!=null)line.enabled=false;}
        void ResetMarks(){
            foreach(var f in marks){f.line.enabled=false;f.end=0;}
            Hide(circle);Hide(pursuer);Hide(bond);Hide(hoard);Hide(link);Hide(relay);Hide(trail);
        }
        // A player must see the warning, and a floor cannot take a second
        // bite out of the same dodge or an ongoing knockdown.
        void Harm(float fraction,Vector3 from,MonsterController origin){
            if(!Live(origin)||age<grace||age-lastTrap<1.05f||age-impact<.65f||
               hero.IsFalling||hero.IsPartAttacking||hero.IsBackAttacking||!hero.IsTargetable()||
               hero.Status!=null&&hero.Status.IsGroggy||hero.CharacterAnimation==null||
               hero.CharacterAnimation.IsUntouchable()||hero.CharacterAnimation.IsKnockdown())return;
            lastTrap=age;
            if(hero.HP.IsInvincible){
                var lens=CombatView.ForGame(gm);
                if(lens!=null)lens.Dodge(hero,false);
                return;
            }
            // Use the native damage path so extra life, equipment, guard
            // and recovery still run. No manual subtraction from player HP.
            var hit=new GroundHit();
            hit.cost=hero.HP.maxHealth*fraction;
            hit.Init(origin,hero,ActionType.Floor,new SDataAffect{
                Name="TrialFloor",Type=AffectType.Damage,NumDot=1,Defensible=true,GuardAttackLevel=1,
                EffectName=string.Empty,EffectDummyName=string.Empty},Feet(hero)-from,false);
            hero.AddAffect(hit);
        }
        sealed class GroundHit:Affect_Damage{
            internal float cost;
            protected override void CalculateDamage(){
                if(target.HP.IsInvincible){isEvaded=true;return;}
                base.CalculateDamage();
                if(!isEvaded)physicalDamage=cost*(IsGuarded()?.25f:1f);
            }
        }
        void Fields(float dt,Vector3 feet,MonsterController anchor){
            if(ink==null)return;
            if(Has(Trial.Sanctuary|Trial.Refuge)){
                if(Has(Trial.Refuge)){
                    if(local>=refugeAt){
                        destination=Walkable(feet+Dir((float)rng.NextDouble()*Tau)*3.7f,feet);
                        refugeAt=local+12;
                    }
                    center=Vector3.MoveTowards(center,destination,2.1f*dt);
                }
                float r=Has(Trial.Refuge)?3.6f:TrialRules.Band(0,local);
                Ring(circle,center,r,safe);
                outside=Dist(feet,center)>r;
                if(local>3&&outside&&age>=grace&&circle!=null)Harm(.058f,center,anchor);
            }
            if(Has(Trial.Hunt)){
                blade=Vector3.MoveTowards(blade,feet,dt*(1.42f+.053f*floor));
                Ring(pursuer,blade,1.15f,red);
                Path(trail,blade,blade+Vector3.up*(1.45f+.35f*Mathf.Sin(age*6)),amber,.25f);
                if(local>2&&pursuer.isVisible&&Dist(blade,feet)<1.15f)Harm(.16f,blade,anchor);
            }
            if(local>=nextMark&&Has(Trial.Meteor|Trial.Lightning|Trial.Curse|Trial.Fire|Trial.Fracture|Trial.Pool)){
                float angle=(float)rng.NextDouble()*Tau;
                if(Has(Trial.Fire))Mark(center,.52f,1.55f,5,2,angle);
                else if(Has(Trial.Lightning))Mark(feet,.68f,1.3f,.35f,1,angle);
                else if(Has(Trial.Curse|Trial.Pool))Mark(feet,1.6f,1.42f,4,0,0);
                else{
                    Mark(feet,Has(Trial.Meteor)?1.65f:2.15f,1.35f,Has(Trial.Meteor)?.45f:4.7f,0,0);
                    if(Has(Trial.Meteor))Mark(Walkable(feet+Dir(angle)*3.3f,feet),1.5f,1.75f,.4f,0,0);
                }
                nextMark=local+(Has(Trial.Fire)?8:Has(Trial.Curse)?3.4f:5.2f)-Mathf.Min(1.4f,floor*.08f);
            }
            for(int j=0;j<marks.Count;j++){
                Field m=marks[j];
                if(age>=m.end){m.line.enabled=false;continue;}
                float active=age-m.start;
                var c=active<0?amber:red;
                bool touch;
                if(m.kind==0){
                    Ring(m.line,m.center,m.radius,c);
                    touch=Dist(m.center,feet)<=m.radius;
                }else{
                    Vector3 dir=Dir(m.angle+(m.kind==2?Mathf.Max(0,active)*.87f:0));
                    Vector3 end=m.center+dir*9;
                    Path(m.line,m.kind==1?m.center-dir*9:m.center,end,c,m.radius*2);
                    Vector3 off=feet-m.center;off.y=0;
                    float dot=Mathf.Clamp(Vector3.Dot(off,dir),m.kind==1?-9:0,9);
                    touch=(off-dir*dot).magnitude<=m.radius;
                }
                if(active<0&&m.line.isVisible)m.seen+=dt;
                if(touch&&m.line.isVisible&&TrialRules.VisibleHit(active,m.end-m.start,m.seen))
                    Harm(.085f+.003f*Mathf.Min(15,floor),m.center,anchor);
            }
        }
        static readonly int[] horde={182591,182690,182620,182600,182650,182710,182691};
        static readonly GameObject[] noPatrol=new GameObject[0];
        MonsterController Spawn(int id,Vector3 feet){
            if(failed.Contains(id)||gm.Enemies==null)return null;
            int living=0;
            foreach(var actor in gm.Enemies)if(Live(actor)&&actor.DetectDistance>0)living++;
            if(living>=8||adds.Count>=5)return null;
            Vector3 pos=feet;
            for(int i=0;i<12;i++){
                pos=Walkable(feet+Dir((float)rng.NextDouble()*Tau)*(i<6?4.6f:2.85f),feet);
                if(Dist(pos,feet)>2.25f)break;
            }
            if(Dist(pos,feet)<=2.25f)return null;
            GameObject prefab;
            if(!prefabs.TryGetValue(id,out prefab)){
                var info=SystemDataMgr.Instance.MonsterMgr.Find(id);
                if(info!=null)prefab=ResourcesMgr.LoadResource("Monster/"+info.Resource) as GameObject;
                if(prefab==null){failed.Add(id);return null;}
                prefabs[id]=prefab;
                var cold=Pools.AddToMonsterPool(prefab,pos,Quaternion.identity);
                if(cold!=null){
                    var ctrl=cold.GetComponent<MonsterController>();
                    if(ctrl!=null)ctrl.LoadAdditionalData();
                }
            }
            var go=Pools.SpawnMonster(prefab,pos,Quaternion.LookRotation(feet-pos));
            if(go==null){failed.Add(id);return null;}
            var a=go.GetComponent<MonsterController>();
            if(a==null||a.behaviorTree==null){failed.Add(id);Pools.Despawn(go);return null;}
            a.Spawner=null;a.MonsterIndex=id;a.OnSpawned();a.Patrol(noPatrol);
            a.StartCombat();
            adds.Add(a);
            return a;
        }
        void Dismiss(MonsterController a){
            if(!Live(a))return;
            a.OnDespawned();Pools.Despawn(a.gameObject);adds.Remove(a);
        }
        void Waves(Vector3 feet,MonsterController anchor){
            for(int j=adds.Count-1;j>=0;j--)if(!Live(adds[j]))adds.RemoveAt(j);
            if(Has(Trial.Assault)&&!spawnedExtra&&local>=summonAt){
                if((!Live(first)||!Live(second))&&local<8)return;
                third=Spawn(extra,feet);
                summonAt=local+1.5f;
                spawnedExtra=Live(third)||local>14;
                if(third!=null)Note("Third champion");
            }
            if(Has(Trial.Parasite)&&!found&&local>=1.5f){
                healer=Spawn(182621,feet);
                if(healer!=null){found=true;Note("Slay the healer");}
            }
            if(Live(healer)){
                Path(link,Feet(healer)+Vector3.up,Feet(anchor)+Vector3.up,safe,.07f);
                if(Leader(anchor)&&local>=nextHeal){
                    anchor.HP.AddHP(anchor.HP.maxHealth*.015f);nextHeal=local+2.7f;
                }
            }else if(link!=null)link.enabled=false;
            if(Has(Trial.Courier)&&!found&&local>=2){
                courier=Spawn(184052,feet);
                if(courier!=null){
                    found=true;courierAt=local+16;Note("Catch the golden knight");
                    if(courier.behaviorTree!=null)courier.behaviorTree.pauseBehavior(false);
                }
            }
            if(Live(courier)){
                Ring(hoard,Feet(courier),.94f,amber);
                if(local>courierAt){Dismiss(courier);courier=null;Note("Courier escaped");}
                else{
                    var pos=Feet(courier);
                    var goal=Walkable(pos+(pos-feet).normalized*4,feet);
                    if(Dist(goal,feet)<1)goal=Walkable(pos+Dir(local)*3,pos);
                    courier.MoveTo(goal,Vector2.up,.69f);
                }
            }else if(hoard!=null)hoard.enabled=false;
            if(local<nextWave)return;
            bool knights=mode==0&&(leaders[0]==184252||leaders[1]==184252);
            bool swarm=Has(Trial.Swarm)&&local<88;
            if(!swarm&&!Has(Trial.Patrol|Trial.Blood))return;
            if(!swarm&&reinforcements>=(mode==1?6+floor:knights?2:Has(Trial.Blood)?12:4))return;
            nextWave=local+(swarm?3.65f:knights?1.5f:5.8f);
            int batch=swarm||mode==1?2:1;
            for(int j=0;j<batch;j++){
                var a=Spawn(knights?(knightWave?184162:184052):horde[rng.Next(horde.Length)],feet);
                if(a==null){nextWave=local+1.3f;break;}
                knightWave=true;reinforcements++;
            }
        }
        void Wake(){
            var a=asleep;asleep=null;
            if(relay!=null)relay.enabled=false;
            if(a==null)return;
            if(a.CharacterAnimation!=null)a.CharacterAnimation.Resume();
            if(a.behaviorTree!=null)a.behaviorTree.resumeBehavior(false);
        }
        void Initiative(){
            MonsterController rest=held;
            if(Has(Trial.Relay)&&Live(first)&&Live(second)){
                int slot=TrialRules.Dormant(local);
                rest=slot==1?second:slot==0?first:null;
            }
            if(rest!=asleep){
                Wake();
                if(!Live(rest)||rest.CharacterAnimation==null||rest.CharacterAnimation.IsAttacking()||
                   rest.CharacterAnimation.IsKnockdown()||rest.IsPartAttacking||rest.IsBackAttacking||
                   !BossArt.CanRestInTrial(rest))return;
                asleep=rest;
                if(rest.behaviorTree!=null)rest.behaviorTree.pauseBehavior(false);
                rest.Stop();rest.CharacterAnimation.Pause();
            }
            if(Live(asleep)){
                // Native hit animations can clear the pause on a resting boss.
                if(asleep.CharacterAnimation!=null&&!asleep.CharacterAnimation.IsPause())
                    asleep.CharacterAnimation.Pause();
                Ring(relay,Feet(asleep),1.35f,blue);
            }
        }
        void Begin(Vector3 feet){
            started=true;center=destination=feet;blade=Walkable(feet+Dir(1)*4.6f,feet);
            grace=age+2.4f;
            ink=CombatView.Glow();
            if(Has(Trial.Sanctuary|Trial.Refuge))circle=Line(33,safe,.14f);
            if(Has(Trial.Hunt)){pursuer=Line(33,red,.21f);trail=Line(2,amber,.22f);}
            if(Has(Trial.Ward))bond=Line(2,blue,.18f);
            if(Has(Trial.Parasite))link=Line(2,safe,.07f);
            if(Has(Trial.Courier))hoard=Line(33,amber,.16f);
            if(Has(Trial.Immortal|Trial.Relay))relay=Line(33,blue,.17f);
            nextWave=2.5f;summonAt=1;nextHeal=4;bloodAt=2;
        }
        void Update(){
            if(current!=this||!Gauntlet.Fighting()){Destroy(gameObject);return;}
            if(legacy||finished)return;
            if(gm==null)gm=Util.GetGameManager() as NormalQuestMgr;
            if(gm==null)return;
            if(gm.CurProcess==GameMgr.GameProcess.WaitEnd||gm.CurProcess==GameMgr.GameProcess.End){
                finished=true;Wake();ResetMarks();return;
            }
            if(gm.IsSuspend||gm.CurProcess!=GameMgr.GameProcess.Play||gm.Enemies==null)return;
            hero=gm.LocalPlayer;
            if(hero==null||hero.HP==null||!hero.HP.IsAlive)return;
            float dt=Mathf.Min(.125f,Time.deltaTime);
            age+=dt;
            Vector3 feet=Feet(hero);
            MonsterController anchor=null;
            float best=99999;
            foreach(var a in gm.Enemies){
                if(!Live(a)||a.DetectDistance<=0)continue;
                float d=Dist(Feet(a),feet);
                if(Leader(a)){
                    if(a.MonsterIndex==leaders[0])first=a;
                    else if(a.MonsterIndex==leaders[1%leaders.Length])second=a;
                    d*=.2f;
                }
                if(d<best){best=d;anchor=a;}
            }
            if(anchor==null){
                if(started){outside=false;ResetMarks();Wake();}
                return;
            }
            if(!started)Begin(feet);
            local+=dt;
            if(Live(held)&&state.Expired(local))RestorePair();
            if(Has(Trial.Immortal|Trial.Relay))Initiative();
            if(bond!=null){
                if(shield>0&&Live(first)&&Live(second))
                    Path(bond,Feet(first)+Vector3.up,Feet(second)+Vector3.up,blue,.17f);
                else bond.enabled=false;
            }
            if(Has(Trial.Blood)&&local>=bloodAt){
                bloodAt=local+1;
                if(hero.HP.NormalizedHP>.08f)hero.HP.AddHP(-hero.HP.maxHealth*.008f);
            }
            Waves(feet,anchor);
            Fields(dt,feet,anchor);
        }
        GUIStyle info;
        void OnGUI(){
            if(!started||finished||gm==null||gm.IsSuspend||Event.current.type!=EventType.Repaint)return;
            if(Has(Trial.Darkness)){
                // Leave the weapon, ground and controls visible. Dim the edges.
                Color old=GUI.color;
                for(int i=0;i<9;i++){
                    float w=Screen.width*(.025f+i*.021f);
                    GUI.color=new Color(.028f,.015f,.038f,.092f);
                    GUI.DrawTexture(new Rect(0,0,w,Screen.height),Texture2D.whiteTexture);
                    GUI.DrawTexture(new Rect(Screen.width-w,0,w,Screen.height),Texture2D.whiteTexture);
                }
                GUI.color=old;
            }
            string t=outside?"Return to the circle":
                age<showUntil?message:
                Live(held)?"Bond   "+Mathf.CeilToInt(state.until-local)+"s":
                Has(Trial.Swarm)&&local<90?"Survive   "+Mathf.CeilToInt(90-local)+"s":
                Live(third)?"Defeat the third champion":
                Live(courier)?"Courier   "+Mathf.CeilToInt(courierAt-local)+"s":
                shield>0?"Shared ward   "+Mathf.CeilToInt(shield):"";
            if(t.Length==0)return;
            if(info==null){info=new GUIStyle(GUI.skin.label);info.alignment=TextAnchor.MiddleCenter;info.normal.textColor=Color.white;}
            info.fontSize=Mathf.Max(13,Screen.height/32);
            // Reserve the top quarter for the native stack of health bars.
            float boxWidth=Mathf.Min(Screen.width*.67f,info.fontSize*(2+t.Length*.54f));
            var rect=new Rect((Screen.width-boxWidth)*.5f,Screen.height*.244f,boxWidth,Screen.height*.059f);
            var previous=GUI.color;
            GUI.color=new Color(.04f,.026f,.033f,.74f);
            GUI.DrawTexture(rect,Texture2D.whiteTexture);
            GUI.color=previous;
            info.normal.textColor=outside?safe:Color.white;
            GUI.Label(rect,t,info);
        }
        void OnDestroy(){
            Wake();
            if(current==this)current=null;
            if(ink!=null)Destroy(ink);
        }
    }
}
