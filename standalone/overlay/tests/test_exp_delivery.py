"""Check the deployed Rift variants without counting different labels as new moves."""
from pathlib import Path
import os
import subprocess
import unittest


SRC = Path(__file__).resolve().parents[1] / "expansion"
AUDIT = os.environ.get("IRE_BOSS_AUDIT_DIR")
IMAGE = os.environ.get("IRE_BOSS_MONO_IMAGE")
CHECK = r"""
using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;
using Ire;
using Move=Ire.StrikePlan.Move;
using Motion=Ire.StrikePlan.Motion;
class Delivery {
    static void Assert(bool b,string why){if(!b)throw new Exception(why);}
    static Vector3 Z=Vector3.forward,O=Vector3.zero;

    // Quantize by actual damage coverage. Listing the same sectors in a
    // different order or changing only a name cannot satisfy this test.
    static string Stroke(StrikePlan p){
        var shape=new StringBuilder();
        for(int radial=1;radial<=32;radial++){
            ulong mask=0;
            for(int slice=0;slice<64;slice++){
                float a=slice*Mathf.PI/32;
                var ray=new Vector3(Mathf.Sin(a),0,Mathf.Cos(a));
                if(p.Hits(ray*(radial*.33f)))mask|=1UL<<slice;
            }
            shape.Append(mask.ToString("X16"));
        }
        return shape.ToString();
    }
    static void Main(){
        var plan=new StrikePlan();
        var shared=new StrikePlan();
        for(int hand=-1;hand<=1;hand+=2){
            var opening=new HashSet<string>();
            for(int rig=0;rig<=15;rig++){
                bool veil=rig==15;int id=veil?12:rig;
                for(int phase=0;phase<=StrikePlan.FinalStage(id);phase++){
                    int n=StrikePlan.Deck(id,phase);
                    for(int slot=veil?1:0;slot<n;slot+=id==12?2:1){
                        Move m=StrikePlan.Select(id,phase,slot);
                        string variant="";
                        for(int b=0;b==0||b<plan.beats;b++){
                            plan.SetFor(id,veil,m,b,phase,O,Z*2.65f,3.55f,hand);
                            shared.Set(m,b,phase,O,Z*2.65f,3.55f,hand);
                            Assert(plan.power==shared.power&&plan.beats==shared.beats&&
                                plan.melee==shared.melee&&plan.ReaimNext()==shared.ReaimNext(),"catalog mismatch "+m);
                            Assert(plan.windup>=-.145f&&plan.windup<=.085f,"windup "+m);
                            Assert(!plan.melee||b!=0||StrikePlan.CloseMove(m),"out of range "+m);
                            if(phase==0)variant+="/"+plan.motion+Stroke(plan);
                            if(m==Move.HaftBash){
                                if(id==1)Assert(plan.motion==Motion.Backhand&&plan.zones[0].halfAngle>50,"bell");
                                if(id==6)Assert(plan.motion==Motion.Overarm&&plan.zones[0].halfAngle<50,"hammer");
                                if(id==12)Assert(plan.motion==Motion.Thrust&&plan.zones[0].Lane,"jab");
                            }
                            if(m==Move.Mourner)Assert(plan.motion==(b==0?Motion.Fold:Motion.Unfurl),"veil");
                        }
                        if(phase==0)Assert(opening.Add(variant),"duplicate opening delivery "+rig+" "+m);
                    }
                }
            }
            Assert(opening.Count==216,"opening count");
        }
    }
}
"""


@unittest.skipUnless(IMAGE and AUDIT, "Requires local Unity and Mono")
class Delivery(unittest.TestCase):
    def test_rift_openers_and_parry_contract(self):
        refs = Path(AUDIT).resolve() / "ire-audit"
        result = subprocess.run([
            "docker", "run", "--pull=never", "-i", "--rm", "--network", "none",
            "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--tmpfs", "/tmp:rw,size=40m", "-v", f"{refs}:/refs:ro", "-v", f"{SRC}:/src:ro",
            IMAGE, "sh", "-ec",
            "cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; "
            "mcs -out:/tmp/check.exe -r:/refs/UnityEngine.dll /tmp/check.cs /src/StrikePlan.cs "
            "/src/Combinations.cs; mono /tmp/check.exe"
        ], text=True, input=CHECK, capture_output=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
