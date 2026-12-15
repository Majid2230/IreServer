"""Exercise procedural geometry and animation without launching Android.

Use the same two opt-in environment variables as test_exp_boss_runtime.
The minimal node implementation checks parent order, pose targets, vertex
limits and finite coordinates. It does not emulate materials or renderers.
"""
from pathlib import Path
import os
import subprocess
import unittest

SRC=Path(__file__).resolve().parents[1] / 'expansion'
s=(SRC/'BossArt.cs').read_text()
m=(SRC/'BossMotion.cs').read_text()
code=s[:s.index('        MonsterController actor;')].replace(' : MonoBehaviour','')
code+=s[s.index('        readonly List<Vector3> points'):s.index('        public static void Attach')]
code+=s[s.index('        void Face('):s.index('        void Lamp(')]
code+=s[s.index('        void Lamp('):s.rindex('    }')]
code+=m[m.index('        float run,'):m.index('        int lastState')]
code+=m[m.index('        void Sculpt()'):m.index('        void Build()')]
code+=m[m.index('        static float Ease('):m.index('        static float Chase')]
code+="""
        float age; int family;
        static System.IO.BinaryWriter bw;
        bool[] exists=new bool[32];
        float[,] pose=new float[32,6];
        int tris, joints;
        void Node(int id,int parent,Vector3 center,float size=1f){
            Silhouette(id);
            if(exists[id] || (parent>=0&&!exists[parent]))throw new Exception("Bad hierarchy");
            exists[id]=true;meshesSeed=id+1;
            if(points.Count>65535 || points.Count%3!=0 || points.Count!=texels.Count)throw new Exception("Invalid "+design+" "+points.Count);
            tris+=points.Count/3; joints++;
            bw.Write(id);bw.Write(parent);bw.Write(center.x);bw.Write(center.y);bw.Write(center.z);bw.Write(size);
            bw.Write(points.Count);
            for(int i=0;i<points.Count;i++){
                Vector3 v=points[i];
                if(!(v.sqrMagnitude<256))throw new Exception("Nonfinite");
                if(!(texels[i].x>0 && texels[i].x<.5f && texels[i].y>0 && texels[i].y<1))throw new Exception("UV outside skin");
                bw.Write(v.x);bw.Write(v.y);bw.Write(v.z);bw.Write(texels[i].x);bw.Write(texels[i].y);
            }
            points.Clear();texels.Clear();
        }
        void P(int id,float a,float b,float c){P(id,a,b,c,O);}
        void P(int id,float a,float b,float c,Vector3 off){
            if(!exists[id])throw new Exception("Missing bone "+id+" design "+design);
            pose[id,0]=a;pose[id,1]=b;pose[id,2]=c;pose[id,3]=off.x;pose[id,4]=off.y;pose[id,5]=off.z;
        }
        void ValidatePaving(){
            VenueBuild();
            if(points.Count<3||points.Count>12000||points.Count%3!=0||texels.Count!=points.Count)
                throw new Exception("Bad relief geometry "+design);
            for(int i=0;i<points.Count;i++){
                var v=points[i];
                if(!(v.sqrMagnitude<58)||v.y>.55f || v.y<-.36f)
                    throw new Exception("Venue extent "+design+" "+i);
                if(v.sqrMagnitude<24 && v.y>=.079f)
                    throw new Exception("Relief covers warning "+design+" "+i);
                if(!(texels[i].x>0&&texels[i].x<.5f&&texels[i].y>0&&texels[i].y<1))
                    throw new Exception("Invalid relief UV "+design);
            }
            points.Clear();texels.Clear();
        }
        void Run(int d){
            queen=d==30;
            design=queen?12:d;rig=rigs[design];bw.Write(house[design]);
            int hip=queen?16:0;
            Sculpt();if(points.Count>0 || joints<2)throw new Exception("incomplete");
            ValidatePaving();
            bw.Write(-1);
            float total=0;
            for(int f=0;f<300;f++){
                age=f/30f;courtRime=Ease((f-110)/18f)-Ease((f-200)/18f);stride=age*6.5f;run=Ease((age-.6f)*2)*Ease((2.6f-age)*2);
                phase=f<110?0:f<194?1:2;
                float strikeAt=age<4?3.18f:age<6.8f?4.89f:8.24f;
                float e=age-strikeAt;
                variant=age<4?0:age<6.8f?1:2;
                wind=Ease((e+.69f)*2.9f)*(1-Ease((e+.13f)*8));
                strike=Ease((e+.133f)*8)*(1-Ease((e-.055f)/.23f));
                follow=Ease(e/.19f)*(1-Ease((e-.2f)/.34f));
                ritual=Ease((age-5.36f)*1.44f)*(1-Ease((age-6.49f)*6));
                burst=Ease((age-6.47f)*7)*(1-Ease((age-6.66f)*2.1f));
                flinch=Ease((age-3.69f)*12)*(1-Ease((age-3.81f)*4));
                death=Ease(age-8.94f);
                float a=pose[hip,0];Animate();total+=Mathf.Abs(pose[hip,0]-a);
                if(design==12 && (exists[16-hip] || !exists[hip+15]))throw new Exception("Incorrect royal skeleton");
                for(int j=0;j<32;j++)for(int i=0;i<6;i++){
                    float v=pose[j,i];
                    if(float.IsInfinity(v)||float.IsNaN(v))throw new Exception("bad pose");
                    bw.Write(v);
                }
            }
            if(tris<500 || tris>20000 || total<1)throw new Exception("Empty or static rig "+design);
            Console.Error.WriteLine("design "+design+" joints "+joints+" triangles "+tris+" pitch travel "+total);
        }
        static void Main(){bw=new System.IO.BinaryWriter(System.IO.Stream.Null);
        for(int i=0;i<31;i++)new BossArt().Run(i);
        bw.Flush();}
    }
}
"""

AUDIT=os.environ.get("IRE_BOSS_AUDIT_DIR")
IMAGE=os.environ.get("IRE_BOSS_MONO_IMAGE")
@unittest.skipUnless(AUDIT and IMAGE, "Requires local Unity references and a local Mono image")
class Animation(unittest.TestCase):
    def test_300_frames_per_design(self):
        refs=Path(AUDIT).resolve()/"ire-audit"
        result=subprocess.run(["docker","run","--pull=never","-i","--rm",
            "--network","none","--read-only","--cap-drop","ALL",
            "--security-opt","no-new-privileges","--tmpfs","/tmp:rw,size=100m",
            "-v",f"{refs}:/refs:ro","-v",f"{SRC}:/src:ro",IMAGE,"sh","-ec",
            "cat > /tmp/probe.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; "
            "mcs -out:/tmp/probe.exe -r:/refs/UnityEngine.dll /tmp/probe.cs /src/*Forms.cs; "
            "mono /tmp/probe.exe"], text=True, input=code, capture_output=True,timeout=90)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(result.stderr.count('pitch travel '),31,result.stderr)
