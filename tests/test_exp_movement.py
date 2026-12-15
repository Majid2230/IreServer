"""Exercise the joint layer on the real rig hierarchy at both frame rates."""
from pathlib import Path
import os
import runpy
import subprocess
import unittest

SRC = Path(__file__).resolve().parents[1] / "expansion"
AUDIT = os.environ.get("IRE_BOSS_AUDIT_DIR")
IMAGE = os.environ.get("IRE_BOSS_MONO_IMAGE")

CHECK = r"""
        void CheckLayer(CombatPose layer,bool veil){
            if(!exists[layer.mask]||!exists[layer.port]||!exists[layer.starboard])
                throw new Exception("Missing pivot "+design);
            if(design==12 && (layer.port>=16)!=veil)throw new Exception("Frozen arm");
            if(!(layer.shift.sqrMagnitude<2 && layer.angles.sqrMagnitude<160000 &&
                 layer.left.sqrMagnitude<30000 && layer.right.sqrMagnitude<30000 &&
                 layer.head.sqrMagnitude<15000))throw new Exception("Joint range "+design);
        }
        void CheckSteps(){
            var hero=new Vector3(0,0,3);
            var plan=new StrikePlan();
            for(int w=0;w<=(design==12?1:0);w++){
                bool veil=w==1;
                if(veil!=queen)continue;
                var routes=new HashSet<Footwork.Route>();
                var attacks=new HashSet<StrikePlan.Move>();
                for(int phase=0;phase<3;phase++){
                    var route=Footwork.Sample(design,phase,0,veil,.5f,O,hero);
                    if(!routes.Add(route.route))throw new Exception("Same movement "+design);
                    var far=Footwork.Sample(design,phase,0,veil,.5f,O,Z*14);
                    if(far.goal.z<10.5f)throw new Exception("No pursuit "+design);
                    var routesForStage=new HashSet<Footwork.Route>();
                    for(int turn=0;turn<8;turn++){
                        var variation=Footwork.Sample(design,phase,turn,veil,.5f,O,hero);
                        routesForStage.Add(variation.route);
                    }
                    if(routesForStage.Count<2)throw new Exception("No return step "+design);
                    var mirror=Footwork.Sample(design,phase,0,veil,.5f,O,-hero);
                    if(Math.Abs(mirror.goal.x+route.goal.x)>.001f)throw new Exception("Asymmetric route");
                    var move=StrikePlan.Choose(design,phase,0,veil);
                    if(!attacks.Add(move))throw new Exception("Repeating opener "+design);
                    if(phase>0 && move<StrikePlan.Move.PearlDive)throw new Exception("Missing phase string");
                    // Sample every joint layer, including four-hit finishers
                    // and all variations at the instant of contact and recoil.
                    for(int n=veil?1:0;n<StrikePlan.Deck(design,phase);n+=design==12?2:1){
                        var moveKey=StrikePlan.Select(design,phase,n);
                        for(int beat=0;beat==0||beat<plan.beats;beat++){
                            plan.Set(moveKey,beat,phase,O,hero,3.4f,1);
                            for(int f=0;f<=40;f++){
                                float u=Math.Min(1,f/30f);
                                float windUp=Ease(u/.68f)*(1-Ease((u-.78f)/.22f));
                                float land=Ease((u-.78f)/.22f);
                                float after=Ease((f-30)/10f);
                                foreach(int arm in new[]{1,-1}){
                                    var layer=CombatPose.Sample(design,phase,veil,new Footwork(),
                                        plan.motion,true,arm,u,windUp,land*(1-after),after,0);
                                    CheckLayer(layer,veil);
                                }
                            }
                        }
                    }
                    foreach(int rate in new[]{30,60}){
                        int duration=(int)Math.Ceiling(route.period*rate);
                        for(int tick=0;tick<=duration;tick++){
                            var step=Footwork.Sample(design,phase,0,veil,tick/(float)duration,O,hero);
                            if(!(step.goal.sqrMagnitude<100&&step.speed>0&&step.period>.4f))
                                throw new Exception("Invalid waypoint "+design);
                            var walking=CombatPose.Sample(design,phase,veil,step,0,false,1,0,0,0,0,0);
                            CheckLayer(walking,veil);
                        }
                        for(int b=0;b==0||b<plan.beats;b++){
                            plan.Set(move,b,phase,O,hero,3.4f,1);
                            int frames=(int)Math.Ceiling(plan.warning*rate);
                            float sum=0;
                            for(int tick=0;tick<=frames;tick++){
                                float u=tick/(float)frames;
                                float charge=Ease(u/.68f)*(1-Ease((u-.78f)/.22f));
                                float impact=Ease((u-.78f)/.22f);
                                var pose=CombatPose.Sample(design,phase,veil,new Footwork(),
                                    plan.motion,true,1,u,charge,impact,0,0);
                                CheckLayer(pose,veil);
                                sum+=pose.left.sqrMagnitude+pose.right.sqrMagnitude+pose.angles.sqrMagnitude;
                            }
                            if(phase>0&&sum<100)throw new Exception("Static attack "+design);
                        }
                    }
                }
                Console.WriteLine("Mobile rig "+design+" "+veil);
            }
        }
"""


@unittest.skipUnless(AUDIT and IMAGE, "Requires local Unity references and a local Mono image")
class Movement(unittest.TestCase):
    def test_all_designs_and_both_wardens(self):
        code = runpy.run_path(str(Path(__file__).with_name("test_exp_motion.py")))["code"]
        code = code.replace("        void Run(int d){", CHECK + "\n        void Run(int d){")
        code = code.replace("Sculpt();if", "Sculpt(); CheckSteps(); if")
        refs = Path(AUDIT).resolve() / "ire-audit"
        result = subprocess.run([
            "docker", "run", "--pull=never", "-i", "--rm", "--network", "none",
            "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--tmpfs", "/tmp:rw,size=96m", "-v", f"{refs}:/refs:ro", "-v", f"{SRC}:/src:ro",
            IMAGE, "sh", "-ec",
            "cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; "
            "mcs -r:/refs/UnityEngine.dll -out:/tmp/check.exe /tmp/check.cs /src/*Forms.cs "
            "/src/Footwork.cs /src/CombatPose.cs /src/StrikePlan.cs /src/Combinations.cs; "
            "mono /tmp/check.exe",
        ], text=True, input=code, capture_output=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.count("Mobile rig "), 31)
