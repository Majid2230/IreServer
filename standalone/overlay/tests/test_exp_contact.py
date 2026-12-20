"""The strike zone is a hard limit. Melee also needs a real socket overlap."""
from pathlib import Path
import os
import runpy
import subprocess
import unittest


SRC = Path(__file__).resolve().parents[1] / 'expansion'
AUDIT = os.environ.get('IRE_BOSS_AUDIT_DIR')
IMAGE = os.environ.get('IRE_BOSS_MONO_IMAGE')

CHECK = r"""
        readonly Vector3[] anchors=new Vector3[32];
        readonly int[] parentOf=new int[32];
        readonly float[] jointSize=new float[32];
        readonly CombatStrokes strokes=new CombatStrokes();
        readonly StrikePlan plan=new StrikePlan();
        float timer;
        struct Trial {public bool active;}
        Trial trial;
        class MoveController{
            public MoveController CharacterController {get{return this;}}
            public MoveController CachedTransform {get{return this;}}
            public bool enabled=true;
            public Vector3 lossyScale=Vector3.one,center;
            public float height=1.8f,radius=.3f;
            public Vector3 TransformPoint(Vector3 p){return p;}
        }
        // SOCKETS_AND_GATE
        static void Need(bool condition,string why){if(!condition)throw new Exception(why);}
        static Vector3 Rotate(Vector3 p,Vector3 r){
            r*=Mathf.Deg2Rad;
            float a=Mathf.Cos(r.z),b=Mathf.Sin(r.z);
            Vector3 x=V(a*p.x-b*p.y,b*p.x+a*p.y,p.z);
            a=Mathf.Cos(r.x);b=Mathf.Sin(r.x);
            Vector3 y=V(x.x,a*x.y-b*x.z,b*x.y+a*x.z);
            a=Mathf.Cos(r.y);b=Mathf.Sin(r.y);
            return V(a*y.x+b*y.z,y.y,a*y.z-b*y.x);
        }
        Vector3 World(int side,Vector3 point){
            int root=queen?16:0;
            for(int j=StrokeJoint(side);j>=0;j=parentOf[j]){
                var k=strokes.keys[j];
                Need(k.weight>.99f,"unbound contact");
                point=Rotate(point*jointSize[j],k.angles);
                if(j==root)point=Rotate(point,Y*strokes.rotation);
                point+=anchors[j]+k.offset;
            }
            point*=heights[design]/2.35f;
            var right=V(plan.forward.z,0,-plan.forward.x);
            return plan.origin+right*point.x+Y*point.y+plan.forward*point.z;
        }
        Vector3 StrokeBase(int side){return World(side,O);}
        Vector3 StrokeTip(int side){return World(side,LocalStrokeTip(side));}
        void WindowChecks(){
            var sweep=new BladeWindow();
            Vector3 point;
            Need(!sweep.Touch(O,2,.3f,.15f,out point),"empty window");
            sweep.Add(.8f,-X,-X);
            sweep.Add(.9f,X,X);
            Need(sweep.Touch(O,2,.3f,.15f,out point)&&point.sqrMagnitude<.0001f,"tunnel");
            Need(!sweep.Touch(Y*1.3f,2,.3f,.15f,out point),"overhead");
            Need(!sweep.Touch(Z*.46f,2,.3f,.15f,out point),"beyond edge");
            sweep.Add(1.01f,X,X);
            Need(!sweep.Touch(O,2,.3f,.15f,out point),"expired sweep");
            sweep.Add(1.3f,-X,-X);
            Need(!sweep.Touch(O,2,.3f,.15f,out point),"lag bridge");
            sweep.Add(.1f,X,X);
            Need(!sweep.Touch(O,2,.3f,.15f,out point),"stale beat");
            sweep.Clear();
            sweep.Add(.7f,Y*2,Y*2);
            sweep.Add(.8f,-Y*2,-Y*2);
            Need(sweep.Touch(O,2,.3f,.15f,out point),"vertical");
            sweep.Clear();
            sweep.Add(.5f,X,-X);
            Need(sweep.Touch(O,2,.3f,.15f,out point),"middle of edge");
            Need(!sweep.Touch(O,2,0,.15f,out point),"disabled target");
        }
        void Run(int d){
            if(d==0)WindowChecks();
            queen=d==30;
            design=queen?12:d;rig=rigs[design];
            Sculpt();
            for(int side=-1;side<=1;side+=2)
                strokes.Bind(side,StrokeJoint(side),LocalStrokeTip(side),anchors,parentOf);
            int count=0,absent=0;
            var hero=new MoveController();
            Vector3 a,b;
            var p=V(-6,.4f,3);
            for(int phase=0;phase<=StrikePlan.FinalStage(design);phase++){
                int tier=design>=15&&design<=17?14:StrikePlan.Difficulty(design,181101);
                int total=StrikePlan.Deck(design,phase,tier);
                for(int turn=queen?1:0;turn<total;turn+=design==12?2:1){
                    var move=StrikePlan.Select(design,phase,turn,tier);
                    for(int beat=0;beat==0||beat<plan.beats;beat++)for(int hand=-1;hand<=1;hand+=2){
                        foreach(float r in new[]{1.1f,1.75f,2.51f,3.27f,StrikePlan.ContactRange(design)}){
                            var t=p+V(.6f*hand,0,-.8f)*r;
                            plan.SetFor(design,queen,move,beat,phase,p,t,2.15f+heights[design]*.336f,hand);
                            plan.Tune(tier,phase,false);
                            plan.PairTiming(queen?181018:181000+design,design>=10&&design<=14);
                            if(!plan.melee)continue;
                            if(plan.Twin){
                                float scaleTest=heights[design]/2.35f;
                                for(int j=0;j<=32;j++){
                                    float tCheck=plan.Link?plan.warning+plan.recovery*(j/32f):plan.warning*j/32f;
                                    strokes.Sample(design,queen,phase,plan,hand,tCheck,scaleTest);
                                    foreach(var key in strokes.keys){
                                        Need(key.weight>=0&&key.weight<=1.0001f&&key.offset.sqrMagnitude<64&&
                                             key.angles.sqrMagnitude<200000,"invalid paired pose "+move);
                                    }
                                }
                            }
                            ResetContacts();
                            hero.center=t+Y;
                            Need(Touching(hero,out a,out b)==0,"carry over");
                            float scale=heights[design]/2.35f;
                            timer=plan.warning;
                            strokes.Sample(design,queen,phase,plan,hand,timer,scale);
                            SampleContacts();
                            int mask=Touching(hero,out a,out b);
                            if(plan.Hits(t)){
                                if(mask==0)throw new Exception("short "+d+" "+move+" "+r+" "+beat+" "+StrokeTip(strokes.Lead)+" "+t);
                                count++;
                            }
                            for(int side=-1;side<=1;side+=2){
                                if(side!=strokes.Lead&&!DualContact)continue;
                                var intent=CombatStrokes.Intent(plan,side);
                                var tip=StrokeTip(side);
                                if((tip-intent).magnitude>.35f)
                                    throw new Exception("gap "+d+" "+move+" "+side+" "+r+" "+(tip-intent).magnitude);
                                hero.center=intent;
                                Need((Touching(hero,out a,out b)&(side<0?1:2))!=0,"tip missed its own aim");
                            }
                            hero.center=t+Y+X*9;
                            Need(Touching(hero,out a,out b)==0,"remote");
                            // A nearby part of the same marker that the blade
                            // never touches cannot damage the player.
                            var inside=plan.zones[0].Point(.85f,.12f);
                            hero.center=inside+Y;
                            if(plan.Hits(inside)&&Touching(hero,out a,out b)==0)absent++;
                            // Check real sampled poses across the final sweep. Even
                            // at low frame rates a hit has to be on the correct
                            // side, and a prior beat must not extend its reach.
                            int hz=hand<0?12:phase==0?30:60;
                            ResetContacts();
                            for(int n=1+(int)(hz*.12f);n>=0;n--){
                                timer=plan.warning-n/(float)hz;
                                strokes.Sample(design,queen,phase,plan,hand,timer,scale);
                                SampleContacts();
                            }
                            hero.center=t+Y;
                            if(plan.Hits(t))Need((Touching(hero,out a,out b)&mask)!=0,"missed in motion");
                            hero.center=t+Y+X*9;
                            Need(Touching(hero,out a,out b)==0,"remote sweep");
                        }
                    }
                }
            }
            Need(count>0&&absent>0,"missing controlled samples for "+d);
            Console.WriteLine("Contact "+d+" centered "+count+" rejected "+absent);
        }
"""


@unittest.skipUnless(IMAGE and AUDIT, "Requires local Mono and Unity references")
class MeleeReach(unittest.TestCase):
    def test_pose_and_contact_volume(self):
        harness = runpy.run_path(str(Path(__file__).with_name('test_exp_motion.py')))['code']
        harness = harness.replace('Silhouette(id);', 'Silhouette(id);parentOf[id]=parent;anchors[id]=center;jointSize[id]=size;')
        motion = (SRC / 'BossMotion.cs').read_text()
        fields = motion[motion.index('        static readonly float[] heights='):motion.index('        readonly Transform[] joints=')]
        effects = (SRC / 'StrikeEffects.cs').read_text()
        fields += effects[effects.index('        enum Trace'):effects.index('        Vector3 StrokeBase(')]
        fields += '        static Color RGB(int n){return new Color();}\n'
        code = (SRC / 'EncounterMotion.cs').read_text()
        fields += code[code.index('        readonly BladeWindow'):code.index('        static BossArt Encounter(')]
        pos = harness.index('        void Run(int d){')
        end = harness.index('        static void Main()')
        harness = "using Move=Ire.StrikePlan.Move; using Motion=Ire.StrikePlan.Motion;\n" + harness[:pos] + CHECK.replace('        // SOCKETS_AND_GATE', fields) + harness[end:]
        refs = Path(AUDIT).resolve() / 'ire-audit'
        proc = subprocess.run([
            'docker', 'run', '--pull=never', '-i', '--rm', '--network', 'none',
            '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--memory', '224m', '--tmpfs', '/tmp:rw,size=96m', '-v', f'{refs}:/refs:ro',
            '-v', f'{SRC}:/src:ro', IMAGE, 'sh', '-ec',
            'cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; '
            'mcs -out:/tmp/check.exe -r:/refs/UnityEngine.dll /tmp/check.cs /src/*Forms.cs '
            '/src/BladeWindow.cs /src/CombatStrokes.cs /src/StrikePlan.cs /src/Combinations.cs; mono /tmp/check.exe'
        ], text=True, input=harness, capture_output=True, timeout=90)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout.count("Contact "), 31)
