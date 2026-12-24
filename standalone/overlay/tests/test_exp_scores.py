"""Check strike windows, swept sockets, phase growth, escape paths and state gates.
Run with the opt-in Mono image and engine references used by test_exp_contact.
This is a model test. NavMesh and CharacterController require an engine test.
"""
import os
import subprocess
import unittest

from pathlib import Path
import runpy
path=Path(__file__).resolve().parents[1]
r=path/'expansion'
code=runpy.run_path(str(path/'tests/test_exp_motion.py'))['code']
fragment=runpy.run_path(str(path/'tests/test_exp_contact.py'))['CHECK']
get=lambda file:(r/file).read_text()
def span(file,a,b):
 s=get(file)
 return s[s.index(a):s.index(b,s.index(a))]
fields=span('BossMotion.cs','        static readonly float[] heights=','        readonly Transform[] joints=')
fields+=span('StrikeEffects.cs','        enum Trace','        Vector3 StrokeBase(')
fields+='        static Color RGB(int n){return new Color();}\n'
fields+=span('EncounterMotion.cs','        readonly BladeWindow','        static BossArt Encounter(')
code=code.replace('Silhouette(id);', 'Silhouette(id);parentOf[id]=parent;anchors[id]=center;jointSize[id]=size;')
fragment=fragment[:fragment.index('        void Run(int d){')].replace('// SOCKETS_AND_GATE',fields)
fragment=fragment.replace('return plan.origin+right*point.x+Y*point.y+plan.forward*point.z;', 'return current+right*point.x+Y*point.y+plan.forward*point.z;')
code='using Move=Ire.StrikePlan.Move; using Motion=Ire.StrikePlan.Motion;\n'+code[:code.index('        void Run(int d){')]+fragment+r'''
        Vector3 current;
        Choreography act=new Choreography();
        static int centered,far,beats,frames,misses,contacts,fields,refocus,escapes;
        static float worst=0,minGap=5,maxGap=0;
        static int arms,cards,fast,casters,combos,choices,locks;
        void Deck(int d,int stage,int grade){
            act.Reset(357+d);
            int num=Choreography.Available(d,stage);
            int prev=-1;uint seen=0;
            int missiles=0;
            for(int i=0;i<num;i++)if(Choreography.Missiles(d,i))missiles++;
            bool armed=d==0||d==5||d==10||d==19||d==24||d==29;
            if(armed)Need(missiles>=1&&missiles<=2,"swordsman missile budget");
            for(int i=0;i<180;i++){
                act.Begin(design,queen,1,O,Z*4);
                act.Draw(stage,grade,i%2==0?2f:6.8f,i%5==0,i%4==1,i%5==2);
                int s=act.selection;
                Need(s>=0&&s<num&&s!=prev,"repeat/phase");
                if(i>0) {
                    Need(!Choreography.Missiles(d,s)||!Choreography.Missiles(d,prev),"repeated throw");
                    Need(Choreography.Length(d,stage,s)<4||Choreography.Length(d,stage,prev)<4,"back to back chain");
                }
                prev=s;seen|=1u<<s;choices++;
            }
            Need(seen==(1u<<num)-1,"starved");
        }
        void Run(int d){
            if(d==0)WindowChecks();
            queen=d==30;
            design=queen?12:d;rig=rigs[design];
            Sculpt();
            for(int side=-1;side<=1;side+=2)strokes.Bind(side,StrokeJoint(side),LocalStrokeTip(side),anchors,parentOf);
            var hero=new MoveController();
            Vector3 a,b;
            float scale=heights[design]/2.35f;
            int last=StrikePlan.FinalStage(design);
            for(phase=0;phase<=last;phase++){
                int n=Choreography.Available(d,phase);
                Need(n>=6&&(phase==0||n>Choreography.Available(d,phase-1)),"stage growth");
                for(int gr=0;gr<15;gr++) Deck(d,phase,gr);
                int grade=d>=15&&d<=17?14:StrikePlan.Difficulty(design,181000+design);
                for(int card=0;card<n;card++){
                int total=Choreography.Length(d,phase,card);
                if(phase==last){cards++;if(total>1)combos++;if(Choreography.Missiles(d,card))casters++;}
                if(card==0)continue;

                foreach(int hz in new[]{12,30,60})foreach(int sign in new[]{-1,1})
                foreach(float distance in new[]{.87f,1.85f,3.7f,5.98f,6.8f}){
                    Vector3 pos=V(-3.7f,0,2.68f),heroFeet=pos+V(.6f*sign,0,-.8f)*distance;
                    act.Begin(design,queen,sign,pos,heroFeet);
                    act.Select(card,grade);
                    float pause=0;
                    string label=" rig="+d+" phase="+phase+" slot="+card+" distance="+distance;
                    for(int j=0;j<total;j++){
                        Need(act.Prepare(plan,j,phase,pos,heroFeet),"bad prep "+d+" "+j+" distance "+distance);
                        if(act.Plant(j))refocus++;
                        Need(plan.count>0&&plan.beats==total&&plan.beat==j&&plan.recovery>=.18f,"bad plan");
                        Need(plan.warning>=.35f&&plan.warning<=1.28f&&(j>0||plan.warning>=.575f),"bad time"+label);
                        if(act.Plant(j))Need(plan.warning>=.50f,"short turn"+label);
                        if(j>0){
                            float gap=pause+plan.warning;minGap=Mathf.Min(minGap,gap);
                            maxGap=Mathf.Max(maxGap,gap);
                            Need(gap>=.53f,"no recovery"+label);
                            if(gap<.59f)fast++;
                        }
                        if(j+1==total)Need(plan.recovery>=.64f,"no punish");
                        pause=plan.recovery;
                        if(act.Throwing) {
                            Need(!plan.melee&&plan.Hits(act.mark)&&plan.count==1&&plan.warning>=.64f,"bad missile");
                            Need(!plan.Hits(act.mark+X*1.56f),"unfair burst");
                            arms++;
                        }

                        Need((act.At(0)-pos).sqrMagnitude<.0001f&&(act.At(1)-act.end).sqrMagnitude<.0001f,"bad start/end");
                        Need(!act.OnCourse(act.end+Y,1)&&!act.OnCourse(act.end+X*.35f,1),"blocked strike");
                        Need(!plan.Hits(heroFeet+X*21),"unbounded");
                        int safe=0;
                        for(int m=0;m<48;m++){
                            float angle=m*Tau/48f;
                            if(!plan.Hits(heroFeet+V(Mathf.Sin(angle),0,Mathf.Cos(angle))*2.56f))safe++;
                        }
                        if(safe<3)throw new Exception("no safe exit "+label+" "+distance+" "+j+" "+safe);
                        escapes++;
                        BeatClock hidden=new BeatClock();
                        int invisible=0;
                        for(int y=0;y<3*hz;y++)if(hidden.Advance(1f/hz,plan.warning,false)==BeatClock.Event.Land)invisible++;
                        Need(invisible==0,"offscreen hit");
                        BeatClock clock=new BeatClock();int events=0;
                        ResetContacts();
                        Vector3 prev=pos;
                        for(int frame=0;frame<3*hz;frame++){
                            var cue=clock.Advance(1f/hz,plan.warning,true);
                            timer=clock.Time;current=act.At(timer/plan.warning);
                            if((prev-current).magnitude>1.49f)throw new Exception("frame leap "+label+" "+j+" "+hz+" "+distance+" "+(prev-current).magnitude);
                            prev=current;
                            if(cue==BeatClock.Event.Recovery)continue;
                            strokes.Sample(design,queen,phase,plan,act.hand,timer,scale);
                            act.Pose(strokes,plan,timer,scale);
                            foreach(var k in strokes.keys)
                                Need(k.weight>=0&&k.weight<=1.0001f&&k.offset.sqrMagnitude<64&&k.angles.sqrMagnitude<200000,"bad pose");
                            frames++;
                            SampleContacts();
                            if(cue!=BeatClock.Event.Land)continue;
                            events++;beats++;
                            if(!plan.melee){fields++;continue;}
                            contacts++;
                            Need(plan.Hits(heroFeet),"bad arc "+d);
                            hero.center=heroFeet+Y;
                            if(Touching(hero,out a,out b)==0){
                                if(misses++<20)Console.Error.WriteLine("SHORT "+d+" "+distance+" "+j+" "+sign+" "+hz+" "+(StrokeTip(strokes.Lead)-heroFeet));
                            }else centered++;
                            float off=(StrokeTip(strokes.Lead)-CombatStrokes.Intent(plan,strokes.Lead)).magnitude;
                            if(off>.15f)Console.Error.WriteLine("OFFSET "+d+" "+card+" "+j+" "+plan.motion+" "+distance+" "+sign+" "+off);worst=Mathf.Max(worst,off);
                            hero.center=heroFeet+Y+X*9;
                            Need(Touching(hero,out a,out b)==0,"distant hit");far++;
                        }
                        Need(events==1,"event count");
                        pos=act.end;
                    }
                }
                Vector3 now=O,previous=Z*3,move=previous;
                act.Begin(design,queen,1,now,move);
                act.Select(card,grade);
                for(int bi=0;bi<total;bi++){
                    move+=X*.38f;
                    Need(act.Prepare(plan,bi,phase,now,move),"moved target");
                    if(act.Plant(bi))previous=move;
                    Need((act.mark-previous).sqrMagnitude<.0001f,"late tracking");
                    now=act.end;locks++;
                }
                }
            }
            Console.Error.WriteLine("Checked rig "+d);
        }
        static void TestRestrictions(){
            for(int rig=0;rig<31;rig++){
                bool veil=rig==30;
                int design=veil?12:rig;
                Need(Choreography.FieldAllows(design,false),"ordinary stage");
                Need(Choreography.FieldAllows(design,true)==(design==14),"persistent fire blocked the Sun");
                for(int bits=0;bits<16;bits++)
                    Need(Choreography.MayBegin(5,5,(bits&1)!=0,(bits&2)!=0,(bits&4)!=0,(bits&8)!=0,3.30f)==(bits==0),"timing gate");
                Need(!Choreography.MayBegin(2,4,false,false,false,false,2.90f),"repeat");
                Need(!Choreography.MayBegin(8,4,false,false,false,false,7.01f),"unreachable");
                int phases=StrikePlan.FinalStage(design)+1;
                for(int phase=0;phase<phases;phase++){
                    var p=new StrikePlan();var route=new Choreography();
                    route.Begin(design,veil,1,O,Z*4.85f);
                    var feet=O;
                    for(int j=0;j<Choreography.Count(rig,phase);j++){
                        var old=route.mark;var target=j==0?old:old+X*.65f;
                        Need(route.Prepare(p,j,phase,feet,target),"step");
                        Need((route.mark-(Choreography.Reacquire(rig,j)?target:old)).sqrMagnitude<.0001f,"aim changed mid attack");
                        if(p.melee){
                            Need(!p.Hits(p.origin-p.forward*1.8f),"behind contact");
                            Need(!p.Hits(p.origin+p.forward*4f),"beyond edge");
                        }else{
                            if(route.key.field==Choreography.Field.Ring)Need(!p.Hits(p.origin+p.forward*1.6f)&&p.Hits(p.origin+p.forward*3.3f),"hollow");
                            if(route.key.field==Choreography.Field.Core)Need(p.Hits(p.origin+p.forward*1.6f)&&!p.Hits(p.origin+p.forward*3.3f),"centre");
                            if(route.key.field==Choreography.Field.Slag||route.key.field==Choreography.Field.Fork)Need(!p.Hits(route.mark),"bad middle");
                        }
                        feet=route.end;
                    }
                    route.active=false;Need(!route.Prepare(p,0,phase,O,Z),"repeat after cancel");
                }
            }
        }
        static void Main(){
            TestRestrictions();
            bw=new System.IO.BinaryWriter(System.IO.Stream.Null);
            for(int i=0;i<31;i++)new BossArt().Run(i);
            Console.Error.WriteLine("SAMPLES beats "+beats+" frames "+frames+" melee "+contacts+" centered "+centered+" farRejected "+far+" area "+fields+" escapes "+escapes+" reacquire "+refocus+" misses "+misses+" maxError "+worst);
            Console.Error.WriteLine("DECK cards "+cards+" combos "+combos+" withProjectile "+casters+" shots "+arms+" draws "+choices+" marks "+locks+" minGap "+minGap+" maxGap "+maxGap+" quick "+fast);
            Need(misses==0&&worst<.35f,"unreliable contact");
        }
    }
}
'''

AUDIT = os.environ.get("IRE_BOSS_AUDIT_DIR")
IMAGE = os.environ.get("IRE_BOSS_MONO_IMAGE")


@unittest.skipUnless(IMAGE and AUDIT, "Requires local Mono and Unity references")
class ScoreTests(unittest.TestCase):
    def test_all_motions(self):
        refs = Path(AUDIT).resolve() / 'ire-audit'
        proc = subprocess.run([
            'docker', 'run', '--pull=never', '-i', '--rm', '--network', 'none',
            '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--memory', '224m', '--tmpfs', '/tmp:rw,size=96m', '-v', f'{refs}:/refs:ro',
            '-v', f'{r}:/src:ro', IMAGE, 'sh', '-ec',
            'cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; '
            'mcs -out:/tmp/check.exe -r:/refs/UnityEngine.dll /tmp/check.cs /src/*Forms.cs '
            '/src/BladeWindow.cs /src/CombatStrokes.cs /src/StrikePlan.cs /src/Combinations.cs /src/Choreography.cs /src/Footwork.cs /src/CombatPose.cs; mono /tmp/check.exe'
        ], text=True, input=code, capture_output=True, timeout=90)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

        self.assertEqual(proc.stderr.count("Checked rig "), 31)
        self.assertIn("misses 0", proc.stderr)
