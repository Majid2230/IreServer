"""Sample the attack rig and check the animated trail tips against the floor."""
import os
from pathlib import Path
import re
import runpy
import subprocess
import unittest

SRC = Path(__file__).resolve().parents[1] / 'expansion'
AUDIT = os.environ.get('IRE_BOSS_AUDIT_DIR')
IMAGE = os.environ.get('IRE_BOSS_MONO_IMAGE')

# Unity's local order is Z, X, Y. Rebuild only the tip chains at impact
# where the authored strike completely replaces the standard idle pose.
CHECK = r"""
        Vector3[] anchor=new Vector3[32];
        int[] parentOf=new int[32];
        static Vector3 Rotate(Vector3 point,Vector3 rot){
            var a=rot*Mathf.Deg2Rad;
            float sx=Mathf.Sin(a.x),sy=Mathf.Sin(a.y),sz=Mathf.Sin(a.z);
            float cx=Mathf.Cos(a.x),cy=Mathf.Cos(a.y),cz=Mathf.Cos(a.z);
            var p=V(point.x*cz-point.y*sz,point.x*sz+point.y*cz,point.z);
            var q=V(p.x,p.y*cx-p.z*sx,p.y*sx+p.z*cx);
            return V(q.x*cy+q.z*sy,q.y,q.z*cy-q.x*sy);
        }
        // SOCKETS
        void Run(int d){
            queen=d==30;
            design=queen?12:d;rig=rigs[design];bw.Write(house[design]);
            int hip=queen?16:0;
            Sculpt();
            var stroke=new CombatStrokes();
            var plan=new StrikePlan();
            int tests=0;
            var distinct=new HashSet<string>();
            for(int phase=0;phase<=StrikePlan.FinalStage(design);phase++){
                int tier=design>=15&&design<=17?14:StrikePlan.Difficulty(design,181101);
                int total=StrikePlan.Deck(design,phase,tier);
                for(int turn=queen?1:0;turn<total;turn+=design==12?2:1){
                    var move=StrikePlan.Select(design,phase,turn,tier);
                    for(int b=0;b==0||b<plan.beats;b++)for(int hand=-1;hand<=1;hand+=2){
                        plan.Set(move,b,phase,O,Z*3.27f,2.15f+heights[design]*.336f,hand);
                        plan.Tune(tier,phase,false);
                        int rate=hand<0?22:60;
                        int count=(int)Math.Ceiling(plan.warning*rate);
                        int recovery=(int)Math.Ceiling(plan.recovery*rate);
                        var load=new Vector3[32];
                        for(int tick=0;tick<=count+recovery;tick++){
                            float timer=tick<count?plan.warning*tick/count:plan.warning+plan.recovery*(tick-count)/recovery;
                            stroke.Sample(design,queen,phase,plan,hand,timer,heights[design]/2.35f);
                            int articulated=0;
                            float displacement=0;
                            for(int j=0;j<32;j++){
                                var key=stroke.keys[j];
                                if(!(key.weight>=0&&key.weight<=1&&key.angles.sqrMagnitude<150000&&key.offset.sqrMagnitude<3))
                                    throw new Exception("Nonfinite joint "+j+" "+design+" "+move+" "+b+" "+key.angles+" "+key.offset);
                                if(key.weight<=0)continue;
                                if(!exists[j])throw new Exception("Absent joint "+j+" design "+design);
                                if(tick==0 || tick==count+recovery)throw new Exception("Missing release "+j+" "+design);
                                if(j==hip)continue;
                                articulated++;
                                if(tick==count/2)load[j]=key.angles;
                                if(tick==count)displacement=Math.Max(displacement,(key.angles-load[j]).magnitude);
                            }
                            if(tick==count && plan.melee){
                               for(int s=-1;s<=1;s+=2){
                                 int j=s<0?left[d]:right[d];
                                 var tip=tips[d];tip.x=Math.Abs(tip.x)*s;
                                 if(design==1&&s<0)tip=Z*.25f;
                                 if(design==5)tip=Z*(s<0?.21f:1.38f);
                                 if(!exists[j])throw new Exception("missing trail anchor "+j+" "+d);
                                 if(s!=stroke.Lead)continue;
                                 for(;j>=0;j=parentOf[j]){
                                    var key=stroke.keys[j];
                                    tip=anchor[j]+key.offset+Rotate(tip,key.angles);
                                 }
                                 tip*=heights[design]/2.35f;
                                 if(!(tip.y>-.07f && tip.y<2.95f && tip.z>.5f && tip.z<5.15f))
                                     throw new Exception("trail height/reach "+d+" "+move+" "+tip);
                               }
                            }
                            if(tick==count){
                                var root=stroke.keys[hip];
                                if(articulated<6||root.weight<.9999f)throw new Exception("No contact "+move+" "+design+" "+articulated);
                                distinct.Add(root.angles.ToString()+root.offset.ToString());
                                if(displacement<24)throw new Exception("Static limbs "+move+" "+design+" "+b);
                            }
                        }
                        tests++;
                    }
                }
            }
            if(distinct.Count<10)throw new Exception("repeated hips "+d);
            Console.WriteLine("Rig "+d+" beats "+tests+" distinct "+distinct.Count);
        }
"""


@unittest.skipUnless(IMAGE and AUDIT, "Requires local Unity and Mono")
class Strokes(unittest.TestCase):
    def test_animated_hits_and_throne_sockets(self):
        source = runpy.run_path(str(Path(__file__).with_name('test_exp_motion.py')))['code']
        source = source.replace('Silhouette(id);', 'anchor[id]=center;parentOf[id]=parent;Silhouette(id);')
        fx = (SRC/'StrikeEffects.cs').read_text()
        sockets = re.findall(r'new Stroke\((\d+),(\d+),([^,]+),', fx)
        self.assertEqual(len(sockets), 31)
        motion = (SRC/'BossMotion.cs').read_text()
        fields = motion[motion.index('        static readonly float[] heights='):motion.index('        readonly Transform[] joints=')]
        for values, name, kind in zip(zip(*sockets), ('left', 'right', 'tips'), ('int', 'int', 'Vector3')):
            fields += "        readonly " + kind + "[] " + name + "={" + ",".join(values) + "};\n"
        i, j = source.index('        void Run(int d){'), source.index('        static void Main()')
        source = source[:i] + CHECK.replace("        // SOCKETS", fields) + source[j:]
        refs = Path(AUDIT).resolve()/'ire-audit'
        result = subprocess.run([
            'docker','run','--pull=never','-i','--rm','--network','none',
            '--read-only','--cap-drop','ALL','--security-opt','no-new-privileges',
            '--memory','224m','--tmpfs','/tmp:rw,size=96m','-v',f'{refs}:/refs:ro',
            '-v',f'{SRC}:/src:ro',IMAGE,'sh','-ec',
            'cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; '
            'mcs -out:/tmp/check.exe -r:/refs/UnityEngine.dll /tmp/check.cs /src/*Forms.cs '
            '/src/CombatStrokes.cs /src/StrikePlan.cs /src/Combinations.cs; mono /tmp/check.exe'
        ], text=True, input=source, capture_output=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.count('Rig '), 31)
