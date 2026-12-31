using System;
using UnityEngine;
using Motion=Ire.StrikePlan.Motion;
using Move=Ire.StrikePlan.Move;
namespace Ire
{
    public sealed class BodyContact:MonoBehaviour
    {
        public MonsterController owner;
        internal int joint;
        static BodyContact recent;
        static int stamp;
        // Trigger -> OnHit -> ApplyAffect -> DamageStatus is synchronous.
        // Prefer the hit volume when available. A capsule-only collision
        // still has the attacker's bearing, as do non-trigger skills.
        internal static float Bearing(MonsterController victim,float fallback){
            var hit=recent;recent=null;
            if(hit==null||hit.owner!=victim||stamp!=Time.frameCount)return fallback;
            if(victim.MonsterIndex==181002||victim.MonsterIndex==370406){
                if(hit.joint==10)return -1;
                if(hit.joint==19)return 1;
            }
            return victim.MonsterIndex==181001&&hit.joint==13?1:fallback;
        }
        // Native attacks deduplicate by gameObject. The two wardens and every
        // moving hit volume therefore refer to one victim for a single swing.
        public static Collider Resolve(Collider other){
            recent=null;
            if(other==null || !other.isTrigger)return other;
            var hit=other.GetComponent<BodyContact>();
            if(hit==null||hit.owner==null||hit.owner.CharacterController==null)return other;
            if(hit.owner.MonsterIndex==181002||hit.owner.MonsterIndex==181001||hit.owner.MonsterIndex==370406){
                recent=hit;stamp=Time.frameCount;
            }
            return hit.owner.CharacterController;
        }
    }

    public sealed partial class BossArt
    {
        static readonly float[] girth={.32f,.45f,.67f,.42f,.45f,.32f,.48f,.55f,.32f,.5f,
             .34f,.48f,.35f,.29f,.38f,.46f,.39f,.31f,.42f,.29f,.45f,.31f,.3f,.42f,.29f,.45f,.31f,.3f,.42f,.29f};
        readonly StrikePlan plan=new StrikePlan();
        readonly Tactics tactics=new Tactics();
        bool driven,casting,landed,deliver,extended,connected;
        int turn,chapter,hand,difficulty;
        bool prelude;
        BeatClock beatClock;
        float timer,rest,oldRadius,oldHeight;
        Vector3 oldCenter;
        CharacterController capsule;
        readonly Choreography passage=new Choreography();
        int nextPassage,passageSide;
        readonly BladeWindow leftSwing=new BladeWindow(),rightSwing=new BladeWindow();
        int contactSides;
        Vector3 contactLeft,contactRight;
        float ContactFraction {get{return design==12&&!queen?.65f:.48f;}}
        bool DualContact {get{return plan.kind==Move.Shears||plan.motion==Motion.Clasp;}}
        void ResetContacts(){
            leftSwing.Clear();rightSwing.Clear();
            contactSides=0;contactLeft=contactRight=O;
        }
        void SampleHand(BladeWindow swing,int side){
            Vector3 tip=StrokeTip(side);
            swing.Add(timer,tip,Vector3.Lerp(tip,StrokeBase(side),ContactFraction));
        }
        void SampleContacts(){
            if(!plan.melee||trial.active||timer<Mathf.Max(plan.warning*.34f,plan.warning-.25f)||timer>plan.warning)return;
            if(DualContact||strokes.Lead<0)SampleHand(leftSwing,-1);
            if(DualContact||strokes.Lead>0)SampleHand(rightSwing,1);
        }
        int Touching(MoveController target,out Vector3 left,out Vector3 right){
            left=right=O;
            var controller=target.CharacterController;
            if(controller==null||!controller.enabled)return 0;
            var tf=target.CachedTransform;
            Vector3 center=tf.TransformPoint(controller.center);
            Vector3 scale=tf.lossyScale;
            float height=controller.height*Mathf.Abs(scale.y);
            float radius=controller.radius*Mathf.Max(Mathf.Abs(scale.x),Mathf.Abs(scale.z));
            // The weapon's contact thickness is in world units. The width
            // of a warning lane must never inflate the width of a blade.
            float edge=design==1||design==2||design==6||design==7||design==12&&!queen?.23f:.17f;
            int sides=0;
            if(leftSwing.Touch(center,height,radius,edge,out left))sides|=1;
            if(rightSwing.Touch(center,height,radius,edge,out right))sides|=2;
            return sides;
        }


        static BossArt Encounter(MoveController source){
            var monster=source as MonsterController;
            if(monster==null || Design(monster.MonsterIndex)<0)return null;
            var art=monster.GetComponent<BossArt>();
            return art!=null && art.driven ? art:null;
        }
        public static SDataAction Filter(MoveController source,SDataAction action){
            if(action==null || (int)action.Target==1)return action;
            return Encounter(source)==null?action:null;
        }
        public static Vector3 ClampMovement(MoveController source,Vector3 move){
            var a=Encounter(source);
            return a!=null && (a.courtFrozen||a.casting||a.openTime>0||a.transition>0||a.broken.Active)?Vector3.zero:move;
        }
        void ContactVolume(int index,Vector3 offset,float radius){
            Transform parent=joints[index];
            if(parent==null)return;
            var go=new GameObject("Hit region "+index);
            go.layer=actor.gameObject.layer;
            go.transform.SetParent(parent,false);
            go.transform.localPosition=offset;
            var region=go.AddComponent<BodyContact>();
            region.owner=actor;region.joint=index;
            // Melee trigger prefabs may have no rigidbody of their own.
            // A kinematic body lets their trigger events reach this branch.
            var rigid=go.AddComponent<Rigidbody>();
            rigid.isKinematic=true;
            rigid.useGravity=false;
            var hit=go.AddComponent<SphereCollider>();
            hit.radius=radius;
            hit.isTrigger=true;
        }
        // Use the same moving joints that carry the visible skulls. A fixed
        // sphere in front of the chest misses a raised head or turned muzzle
        // and remains hittable in empty space during recoil. Contact offsets
        // and radii are in the joint's own units, including its local scale.
        void HeadContact(){
            switch(design){
                case 2: // The Breakwater's mask slides on impact.
                    ContactVolume(1,Z*.071f,.338f);
                    break;
                case 3:
                    ContactVolume(1,Z*.065f,.282f);
                    break;
                case 9: // Ashmouth bends at the neck and skull separately.
                    ContactVolume(2,O,.275f);
                    ContactVolume(3,Z*.187f,.363f);
                    break;
                case 11:
                    ContactVolume(2,Z*.092f,.325f);
                    break;
                case 15:
                    ContactVolume(1,O,.335f);
                    ContactVolume(2,Z*.139f,.351f);
                    break;
                case 18: case 23: case 28:
                    // Hound masks have a quarter-scale parent. Their jaws
                    // project well beyond the controller even at rest.
                    ContactVolume(1,Z*.82f,1.073f);
                    ContactVolume(0,-Z*.505f,.294f);
                    return;
                default: return;
            }
            ContactVolume(0,-Z*.57f,.338f);
        }
        void PrepareEncounter(){
            ResetContacts();
            pursuingMark=false;
            TakeRoute();
            passage.active=false;nextPassage=0;passageSide=1;
            tactics.Reset();
            int id=actor.MonsterIndex;
            passage.Reset(id^Time.frameCount^(queen?379:0));
            difficulty=StrikePlan.Difficulty(design,id);
            prelude=actor.MonsterIndex>=182000 && actor.MonsterIndex<182003;
            OpenExchange();
            OpenWarning();
            OpenTrial();
            casting=deliver=landed=false;
            turn=chapter=0;rest=.95f;
            float r=girth[design];
            capsule=actor.CharacterController;
            if(capsule!=null){
                oldRadius=capsule.radius;oldHeight=capsule.height;oldCenter=capsule.center;
                float units=heights[design]/2.35f;
                capsule.radius=units*r;
                capsule.height=units*(design==2||design==9||design==11||design==15?1.38f:1.85f);
                capsule.center=Y*(capsule.height*.5f);
            }
            if(design==12){
                EnterCourt();
            }else{
                ContactVolume(0,O,r*1.14f);
                HeadContact();
                if(design==0||design==1||design==4||design==16)ContactVolume(1,O,.26f);
                if(design==1||design==6||design==7){
                    ContactVolume(0,X*.45f,.298f);
                    ContactVolume(0,-X*.45f,.298f);
                }
            }
            if(dance!=null)dance.Direct=true;
            driven=true;
        }
        void ReleaseEncounter(){
            EndPassage();
            ResetContacts();
            driven=false;casting=deliver=false;
            if(dance!=null) dance.Holding=dance.Direct=false;
            Hold(false);
            FreeRoute();
            if(capsule!=null){
                capsule.radius=oldRadius;capsule.height=oldHeight;capsule.center=oldCenter;
                capsule=null;
            }
            CloseHazard();
            ExitCourt();
            ClearChapters();
            CloseVenue();
            CloseTrial();
            CloseWarning();
        }
        void Hold(bool on){
            if(dance!=null)dance.Holding=on;
            if(actor==null)return;
            if(on)actor.Move(O);
            var nav=actor.naviAgent;
            if(nav!=null&&nav.enabled&&nav.isOnNavMesh){
                if(on)nav.Stop();
                // Pursue resumes the agent only after choosing a fresh path.
            }
        }
        // A committed approach is a real navmesh run between attacks.
        // Pursue steers toward one snapshot. A sidestep can waste the run.
        // There is no contact damage, teleport or live retargeting in it.
        Vector3 chasePoint;
        bool pursuingMark;
        void FollowThrough(Vector3 prey){
            pursuingMark=false;
            if(prelude||chapterClock.Pending||design==12||actor.MonsterIndex>=350000)return;
            switch(plan.kind){
                case Move.Tongue:case Move.SlagTrail:case Move.IceRun:
                case Move.ColdFront:case Move.WolfTrap:case Move.NightLunge:
                case Move.MarshRun:case Move.Mudwake:case Move.BoarRush:
                case Move.Brackish:case Move.Whiteout:case Move.Keelhaul:
                case Move.IronMark:case Move.FoamCut:
                    break;
                default:return;
            }
            Vector3 position=actor.CachedTransform.position;
            if((prey-position).sqrMagnitude<14.44f)return;
            chasePoint=prey;
            pursuingMark=true;
            // Preserve the recovery before the run and give the new
            // heading a visible plant before starting another warning.
            stepLength=rest=Mathf.Max(.57f,stepLength);
        }
        void Chase(float dt,Vector3 src,Vector3 tgt){
            if(!pursuingMark){Pursue(dt,src,tgt);return;}
            if(rest<=.1f||(chasePoint-src).sqrMagnitude<4.2f){
                pursuingMark=false;
                StopRoute();return;
            }
            Pursue(dt,src,chasePoint,true);
            if(!walking||walker==null||!walker.enabled||!walker.isOnNavMesh)return;
            float u=Mathf.Clamp01(1-rest/stepLength);
            float push=Ease(u/.35f)*(1-Ease((u-.58f)/.32f));
            stepPose.speed=walker.speed=4.53f+push*(2.18f+difficulty*.094f);
            stepPose.tilt.x+=push*16f;
            if(design==9||design==18||design==23||design==28)stepPose.lift-=.16f*push;
        }
        void Leave(bool finished){
            ResetContacts();
            casting=deliver=false;
            Hold(false);warningRenderer.enabled=false;
            bool acted=passage.active;
            if(acted)EndPassage();
            bool extra=trial.active;
            if(extra){trial.Reset();HideLights();}
            extended=connected=false;
            // A cancelled attack goes back into its own warden's deck.
            // Repeated interrupts should never restart the same opener.
            if(acted){
                // No tactics card was drawn. A parry, interruption or missed
                // route grants recovery and cannot replay the same charge.
                if(finished)turn++;
                stepLength=rest=finished?(passage.selection==0?.43f:.30f):.61f;
                return;
            }
            if(pairedStrike){pairedStrike=false;stepLength=rest=.61f;return;}
            if(!finished&&!extra)tactics.Interrupt();
            if(!finished||extra){stepLength=rest=finished?.43f:.54f;return;}
            tactics.Complete();
            turn++;
            stepLength=rest=Interval();
            FollowThrough(plan.prey);
        }
        bool resumePassageAgent;
        void EndPassage(){
            passage.active=false;
            if(resumePassageAgent&&walker!=null&&!walker.enabled&&actor!=null&&actor.gameObject.activeInHierarchy){
                NavMeshHit hit;
                if(NavMesh.SamplePosition(actor.CachedTransform.position,out hit,.42f,-1)){
                    walker.enabled=true;
                    if(walker.isOnNavMesh)walker.Stop();
                }
            }
            resumePassageAgent=false;
        }
        bool UseScores(){
            return !prelude&&actor.MonsterIndex<350000&&!chapterClock.Pending&&
                !JointWindow()&&fracture.lost==0&&capsule!=null&&capsule.enabled;
        }
        bool TryPassage(Vector3 feet,Vector3 target){
            float range=(feet-target).magnitude;
            if(!UseScores()||!Choreography.MayBegin(turn,nextPassage,false,false,false,false,range))return false;
            passage.Begin(design,queen,passageSide,feet,target);
            var reason=turn>=2?exchange.Pick(range):Exchange.Answer.None;
            passage.Draw(chapter,difficulty,range,reason==Exchange.Answer.Delay,
                reason==Exchange.Answer.Reach,reason==Exchange.Answer.Repel);
            passageSide=-passageSide;
            if(PassageBeat(0,feet,target))return true;
            // Curves can graze an obstacle in small rooms. Never warp. Fall
            // back to a stock, planted attack for one exchange.
            passage.active=false;
            nextPassage=turn+1;
            return false;
        }
        bool PassageBeat(int beat,Vector3 feet,Vector3 target){
            if(!passage.Prepare(plan,beat,chapter,feet,target))return false;
            if(plan.melee){
                // Trace the curved approach on the walkable surface. No warp,
                // wall crossing, or snapping the endpoint onto a lower floor.
                if(pursuit==null)pursuit=new NavMeshPath();
                if(!NavMesh.CalculatePath(feet,passage.end,-1,pursuit)||
                    pursuit.status!=NavMeshPathStatus.PathComplete)return false;
                for(int i=1;i<=8;i++){
                    Vector3 point=passage.At(i/8f);
                    NavMeshHit hit;
                    if(!NavMesh.SamplePosition(point,out hit,.43f,-1))return false;
                    Vector3 sample=hit.position;
                    if((sample-point).sqrMagnitude>.13f || !Util.IsOnGround(sample))return false;
                }
            }else if(!fill)return false;
            pursuingMark=false;
            ResetContacts();StopRoute();Hold(true);
            // The 2.5.1 agent has no nextPosition setter. Hand position to
            // the stock CharacterController for the duration of the sequence.
            if(walker!=null&&walker.enabled){walker.enabled=false;resumePassageAgent=true;}
            hand=passage.hand;
            if(design==12)SeparateCourtHits();
            casting=true;landed=deliver=false;timer=0;beatClock=new BeatClock();struck=false;
            newStroke=true;warningRenderer.enabled=false;variant=hand>0?0:1;
            return true;
        }
        bool FollowPassage(Vector3 feet){
            if(!plan.melee)return (feet-passage.start).sqrMagnitude<.64f;
            if(capsule==null||!capsule.enabled)return false;
            float a=Mathf.Clamp01(timer/plan.warning);
            Vector3 step=passage.At(a)-feet;step.y=0;
            if(step.sqrMagnitude>2.25f)return false;
            if(step.sqrMagnitude>.000001f){
                capsule.Move(step-Y*.035f);
            }
            return passage.OnCourse(actor.CachedTransform.position,a);
        }
        void StartBeat(Move move,int beat,Vector3 p,Vector3 t){
            pursuingMark=false;
            ResetContacts();
            StopRoute();
            bool returning=beat==1 && plan.Link && plan.kind==move;
            hand=((beat+turn+chapter)%2==0?1:-1);
            if(trial.active){
                trial.Plan(plan,beat,gm.LocalPlayer.CachedTransform.position);
                hand=-trialMirror;
                UnityEngine.Debug.Log("[Ire] signature "+trial.kind+" beat "+beat+" chapter "+chapter);
            }
            else if(beat>0&&!plan.ReaimNext()){t=plan.prey;p=plan.origin;hand=turn%2==chapter%2?1:-1;}
            else {p=Util.GetGroundContact(p);t=Util.GetGroundContact(t);t.y=p.y;}
            if(!trial.active)plan.SetFor(design,queen,move,beat,chapter,p,t,2.15f+heights[design]*.336f,hand);
            if(!trial.active)fracture.Adapt(design,plan);
            if(!trial.active)plan.Tune(difficulty,chapter,prelude);
            ModifyBeat();
            bool depthSix=design>=10&&design<=14&&GameMgr.game_data!=null&&
                EditionMap.RiftDepth(GameMgr.game_data.Index)==6;
            bool solo=depthSix&&!trial.active&&!pairedStrike&&!extended&&!prelude&&!JointWindow();
            plan.PairTiming(actor.MonsterIndex,solo&&(beat==0||returning));
            if(design==12)SeparateCourtHits();
            casting=true;landed=deliver=false;timer=0;beatClock=new BeatClock();struck=false;
            newStroke=true;
            Hold(true);
            warningRenderer.enabled=false;
            variant=plan.motion==Motion.Left?0:plan.motion==Motion.Right?1:
                    plan.motion==Motion.Snap||plan.motion==Motion.Rush?(hand>0?0:1):2;
        }
        void AdvanceEncounter(float dt,bool alive,bool stagger){
            deliver=false;
            wind=strike=follow=burst=0;
            ritual=Mathf.Sin(transition*Mathf.PI);
            if(heldForPose){heldForPose=false;Hold(false);}
            if(chapter!=phase && !casting){
                pursuingMark=false;
                chapter=phase;turn=0;nextTrial=chapter+1;nextPassage=0;
                ShadeVenue();
                stepLength=rest=.23f;
            }
            if(alive&&(transition>0||broken.Active||groggyWeight>0)){
                if(casting)Leave(false);
                pursuingMark=false;
                StopRoute();Hold(true);heldForPose=true;
                wind=follow=strike=run=0;
                if(broken.Active||groggyWeight>0||stagger)ritual=0;
                else burst=Awakening.At(design,phase,1-transition).flare;
                // Native break effects can overlap the earned damage bonus.
                if(openTime>0&&gm!=null&&!gm.IsSuspend)openTime=Mathf.Max(0,openTime-dt);
                return;
            }
            if(openTime>0){
                if(!alive){openTime=0;Hold(false);}
                else if(gm!=null&&!gm.IsSuspend){
                    openTime=Mathf.Max(0,openTime-dt);
                    Hold(openTime>0);
                    if(openTime>0){run=0;return;}
                }else return;
            }
            var target=actor.TargetController;
            if(target==null && gm!=null)target=gm.LocalPlayer;
            if(!alive || stagger || gm==null || gm.IsSuspend || actor.IsFalling || actor.DetectDistance<=0 ||
               target==null || target.HP==null || !target.HP.IsAlive ||
               (actor.Status!=null&&actor.Status.IsAbnormalActivate(AbnormalType.Explosion))){
                pursuingMark=false;
                StopRoute();
                if(casting)Leave(false);
                return;
            }
            Vector3 src=actor.CachedTransform.position,tgt=target.CachedTransform.position;
            ReadExchange(dt,tgt-src);
            if((tgt-watchPoint).sqrMagnitude>.82f){
                watchPoint=tgt;anchored=0;
            }else anchored+=dt;
            if(!casting){
                rest-=dt;
                if(!target.IsTargetable()){pursuingMark=false;StopRoute();return;}
                if(rest>0 || (src-tgt).sqrMagnitude>100f){Chase(dt,src,tgt);return;}
                if(PairAttack(tgt))return;
                if(!queen)OpenVenue(src,tgt); // One room, one floor.
                if(TryTrial(src)){StartBeat(Move.Point,0,src,tgt);}
                else if(UseScores()&&(src-tgt).sqrMagnitude>6.85f*6.85f&&rest>-1.2f){
                    Pursue(dt,src,tgt,true);return;
                }
                else if(!TryPassage(src,tgt)){
                // Parity is tied to the active skeleton even after a phase shift.
                Move move=tactics.Choose(design,chapter,DeckTurn,queen,tgt-src,anchored,difficulty);
                move=fracture.Available(design,move,turn);
                float limit=StrikePlan.ContactRange(design);
                if(StrikePlan.CloseMove(move) && (tgt-src).sqrMagnitude>limit*limit){
                    if(rest>-(prelude?.76f:1.27f-.012f*difficulty)){Pursue(dt,src,tgt,true);return;}
                    // The hero is kiting a committed melee choice. Keep that
                    // attack in reserve if possible and use a telegraphed ranged
                    // option without stealing the other warden's turn.
                    move=fracture.Available(design,tactics.AtRange(design,queen,DeckTurn),turn);
                    if(StrikePlan.CloseMove(move)){Pursue(dt,src,tgt,true);return;}
                }
                // Some nominal ranged moves leave the whole far lane safe.
                // Keep the two chapter leads, then test the actual snapshot.
                else if(turn>=2 && (tgt-src).sqrMagnitude>5.65f*5.65f && !tactics.CanReach(move)){
                    move=fracture.Available(design,tactics.AtRange(design,queen,DeckTurn),turn);
                    if(StrikePlan.CloseMove(move)){Pursue(dt,src,tgt,true);return;}
                }
                StartBeat(move,0,src,tgt);
                }
            }else{
                if(!passage.active&&(plan.origin-src).sqrMagnitude>2.25f){Leave(false);return;}
                Hold(true);
                bool visible=plan.power==0?Camera.main!=null:OnScreen();
                var cue=beatClock.Advance(dt,plan.warning,visible);
                timer=beatClock.Time;
                if(cue==BeatClock.Event.Cancel){Leave(false);return;}
                if(passage.active && !landed && !FollowPassage(src)){
                    Leave(false);return;
                }
                if(trial.active&&!landed){
                    var hero=gm.LocalPlayer;
                    if(hero==null||hero.HP==null||!hero.HP.IsAlive){Leave(false);return;}
                    if(visible){
                        trial.Sample(hero.CachedTransform.position,beatClock.SampleTime,Mathf.Clamp01(timer/plan.warning),struck);
                        struck=false;
                        if(trial.won){Expose();return;}
                    }
                }
                if(cue==BeatClock.Event.Land){
                    if(trial.active){
                        var hero=gm.LocalPlayer;
                        bool guard=hero.CharacterAnimation!=null&&hero.CharacterAnimation.IsGuarding();
                        trial.Resolve(plan,hero.CachedTransform.position,guard);
                        if(trial.won){Expose();return;}
                    }
                    landed=true;deliver=plan.power>0;timer=plan.warning;
                }
                if(timer>=plan.warning+plan.recovery){
                    if(passage.active){
                        if(chapterClock.Pending||plan.beat+1>=plan.beats||JointWindow()||
                            !PassageBeat(plan.beat+1,src,tgt)){Leave(true);return;}
                    }
                    else if(chapterClock.Pending && !trial.active){
                        Leave(true);return;
                    }
                    else if(plan.beat+1>=plan.beats){
                        // A stationary dodge of a short string can draw a
                        // delayed follow-up. Never chain into an earned
                        // opening, through a handoff, or from a landed hit.
                        if(!trial.active && !extended && !connected && !plan.Twin &&
                           StrikePlan.Pressure(design,chapter,turn,plan.beats,anchored)){
                            extended=true;anchored=0;
                            StartBeat(fracture.Available(design,StrikePlan.Counter(design),turn),0,src,tgt);
                        }else {Leave(true);return;}
                    }else StartBeat(plan.kind,plan.beat+1,src,tgt);
                }
            }
            body.rotation=Quaternion.Slerp(body.rotation,Quaternion.LookRotation(plan.forward),
                                            Ease((timer+.008f)/.33f));
            if(!passage.active)run=0;
            float t=timer-plan.warning;
            float draw=Ease(timer/(plan.warning*.67f));
            float contact=Ease((t+.22f)/.22f);
            wind=draw*(1-contact);
            strike=contact*(1-Ease((t-.058f)/.24f));
            if(plan.Link){
                float back=Mathf.Clamp01(t/plan.recovery);
                strike=contact*(1-Ease(back));
                follow=Ease(back*2)*(1-Ease(back*2-1));
            }else follow=Ease(t/.18f)*(1-Ease((t-.18f)/(plan.recovery-.17f)));
            if(plan.motion==Motion.Coil||plan.motion==Motion.Cry||plan.motion==Motion.Rise||plan.motion==Motion.Fold){
                ritual=wind;burst=strike+follow*.31f;
            }
        }
        void PoseEncounter(){
            ApplyPose();
            if(broken.Active||groggyWeight>0||transition>0)return;
            if(openTime>0){RitePose(0,0,0);return;}
            if(!casting)return;
            float a=wind,b=strike,c=follow;
            if(trial.active)RitePose(a,b,c);
            SampleContacts();
            if(deliver)Impact();
        }
        void Impact(){
            StrikeCue();
            deliver=false;
            if(gm==null||gm.IsSuspend||gm.Players==null||!actor.HP.IsAlive)return;
            CastHazard();
            int rate=plan.power;
            if(!prelude && gm is TimeCrackMgr)
                rate=RiftBalance.CommittedRate(actor.MonsterIndex,rate,plan.beat,plan.beats,chapter,plan.warning,trial.active);
            else if(gm is WorldBossMgr && actor.MonsterIndex==182912)
                rate=RiftBalance.HunterRate(actor.MonsterIndex,rate,plan.beat,plan.beats,plan.warning,trial.active);
            if(prelude)rate/=3;
            // Cap only the opening blow, including the two Throne leads.
            // Later blows, ripostes and phase transitions keep their weight.
            else if(chapter==0 && turn==0 && plan.beat==0 && !trial.active && !extended)
                rate=Mathf.Min(rate,3800);
            bool counter=!trial.active && plan.melee;
            bool canStagger=counter&&!plan.Link&&(!passage.active||plan.beat+1==plan.beats);
            // Keep a physical contact meaningful on an elemental boss.
            // Convert the same pre-mitigation budget, without modifying
            // the actor or any cached damage data used by other moves.
            if(counter)rate=StrikePlan.ContactRate(rate,actor.GetAttackPower(),actor.GetElementPower());
            var data=new SDataAffect{
                Name=passage.active?"Footwork"+passage.rig+"."+passage.selection:trial.active?"Rite"+trial.kind:"Rift"+plan.kind,Type=AffectType.Damage,NumDot=1,
                AttackRate=rate,ElementRate=counter?0:rate,AbnormalRate=counter?0:1600,
                // A first hit must not lock the player into its return.
                Force=canStagger?240:0,Hitanistep=canStagger?1:0,
                Defensible=true,GuardAttackLevel=counter?3:1,Parryable=counter,Fatal=false,HoldTime=0,
                EffectName=string.Empty,EffectDummyName=string.Empty
            };
            int hits=0;
            foreach(var target in gm.Players.ToArray()){
                if(target==null || target==actor || target.HP==null || !target.HP.IsAlive ||
                   target.Status==null || target.Status.IsGroggy ||
                   target.CharacterAnimation==null || target.CharacterAnimation.IsUntouchable() ||
                   target.IsNetPlayer() || target.IsBackAttacking || target.IsPartAttacking ||
                   target.IsFalling || !target.IsTargetable())continue;
                Vector3 feet=target.CachedTransform.position;
                // Strike geometry is a hard outer bound. A physical hit
                // additionally needs an overlap with the animated weapon.
                if(!plan.Hits(feet))continue;
                Vector3 left=O,right=O;
                int sides=counter?Touching(target,out left,out right):0;
                if(counter){
                    if(MissingHand(-1))sides&=~1;
                    if(MissingHand(1))sides&=~2;
                    if(sides==0)continue;
                }
                Vector3 incoming=feet-actor.CachedTransform.position;
                incoming.y=0;
                // The native check precedes invincibility. Finish the whole
                // action only when the player actually gets the riposte.
                if(counter && target.TryParry(incoming) && target.OnSuccessParry(actor)){
                    if(casting)Leave(true);
                    if(actor.HP.IsAlive && !broken.Active && actor.Status!=null && !actor.Status.IsGroggy){
                        broken.Start(1);BeginBreak(1);
                    }
                    UnityEngine.Debug.Log("[Ire] parried "+actor.MonsterIndex+" "+plan.kind);
                    return;
                }
                if(target.HP.IsInvincible){CombatView.ScriptedDodge(gm,target,true);continue;}
                var damage=new Affect_Damage();
                damage.Init(actor,target,counter?ActionType.Body:ActionType.Floor,data,counter?incoming:feet-plan.origin,false);
                target.AddAffect(damage);
                if((sides&1)!=0)contactLeft=left;
                if((sides&2)!=0)contactRight=right;
                contactSides|=sides;
                hits++;connected=true;
            }
            UnityEngine.Debug.Log("[Ire] impact "+actor.MonsterIndex+" "+(passage.active?data.Name+" "+plan.motion:trial.active?trial.kind.ToString():plan.kind.ToString())+" "+(plan.beat+1)+"/"+plan.beats+" hits "+hits+" frames "+beatClock.Frames);
        }
    }
}
