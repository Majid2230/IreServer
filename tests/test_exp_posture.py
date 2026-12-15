"""Run the expansion's actual managed phase and posture math without a player save."""
import os
from pathlib import Path
import subprocess
import unittest

SRC = Path(__file__).resolve().parents[1] / "expansion"
AUDIT = os.environ.get("IRE_BOSS_AUDIT_DIR")
IMAGE = os.environ.get("IRE_BOSS_MONO_IMAGE")

PROBE = r"""
using Ire;
using UnityEngine;
using System;
using System.Collections.Generic;

class VerifyPosture {
    static void Check(bool pass,string msg){if(!pass)throw new Exception(msg);}
    static float Magnitude(Vector3 v){
        Check(v.sqrMagnitude<300000,"invalid pose");return v.magnitude;
    }
    static void Main(){
        var meter=new BreakMotion();
        float white=0;
        Check(meter.Strike(ref white,0,10,2,.5f)==0,"empty meter");
        Check(meter.Strike(ref white,1000,0,3,.4f)==0 && white==0,"free stagger");
        Check(meter.Strike(ref white,1000,20,1,.48f)==0 && white==140,"floor cap");
        meter.Recover(ref white,1000,2);
        Check(white==140,"lost grace period");
        meter.Recover(ref white,1000,1);
        Check(white==75,"HP-dependent recovery");
        Check(meter.Strike(ref white,1000,955,0,0)==1 && white==400,"zero-step overflow");
        foreach(int step in new[]{1,2,3}){
            var b=new BreakMotion();float amount=0;
            Check(b.Strike(ref amount,1000,999,step,0)==0 && amount==999,"premature stagger");
            Check(b.Strike(ref amount,1000,1,step,0)==step,"exact full");
            Check(amount==(step==1?400:step==2?200:0),"wrong carry");
            Check(b.Strike(ref amount,1000,9000,3,0)==0,"stagger loop");
            int n=0;
            while(b.Active&&n<180){
                Check(b.Weight>=0&&b.Weight<=1,"bad recoil");
                if(n==25)Check(b.Weight>.99f,"no collapse");
                b.Start(3);b.Advance(1/60f);n++;
            }
            Check(n>=107&&n<=145&&!b.Active&&b.Weight==0,"stagger restart");
        }
        var phases=new ChapterClock();
        Check(!phases.Advance(2,.1f,2,false,false,false),"early transition");
        Check(phases.Advance(0,.1f,2,true,false,false),"lost threshold");
        Check(phases.Chapter==1,"jumped directly to final phase");
        for(int i=0;i<24;i++)phases.Advance(2,.1f,2,true,true,false);
        Check(phases.Remaining==1,"stagger consumed transition");
        for(int i=0;i<23;i++)phases.Advance(2,.1f,2,true,false,false);
        Check(phases.Chapter==1&&!phases.Active,"missed middle attack");
        Check(phases.Advance(0,.05f,2,true,false,true)&&phases.Chapter==2,"lost final form");
        for(int i=0;i<200;i++)phases.Advance(0,.1f,2,true,false,true);
        Check(phases.Chapter==2&&!phases.Active&&!phases.Pending,"healing undid phase");
        var unique=new HashSet<string>();
        int frames=0;
        for(int d=0;d<30;d++){
            int count=StrikePlan.FinalStage(d);
            for(int p=1;p<=count;p++){
                Check(Awakening.Span(d,p)>1.4f,"too brief");
                string signature="";
                float motion=0;
                for(int f=0;f<=120;f++){
                    frames++;
                    float t=f/120f;
                    Awakening a=Awakening.At(d,p,t);
                    float pose=Magnitude(a.trunk)+Magnitude(a.mask)+Magnitude(a.left)+Magnitude(a.right);
                    Check(Magnitude(a.shift)<.87f,"body lost contact");
                    for(int j=0;j<24;j++){
                        Vector3 at=Awakening.Mote(d,p,t,j);
                        Check(Magnitude(at)<4.5f,"shard bounds");
                    }
                    motion+=pose;
                    if(f%30==14)signature+=a.trunk.ToString()+a.left.ToString();
                    if(f==0||f==120)Check(a.life<.001f&&a.shift.sqrMagnitude<.001f,"snap");
                }
                Check(motion>3800,"invisible transformation");
                Check(unique.Add(signature),"repeated gesture");
            }
        }
        Check(unique.Count==49,"wrong form count");
        Console.WriteLine("49 transitions, "+frames+" frames and 3 stagger windows passed");
    }
}
"""

class Posture(unittest.TestCase):
    def test_combat_preserves_lights_and_removes_prompt(self):
        code=(SRC/"Rites.cs").read_text()
        self.assertIn("UpdateLights();",code)
        self.assertNotIn("GUI.Label",code)
        self.assertNotIn("trial.hint",code)

    @unittest.skipUnless(AUDIT and IMAGE, "Requires supplied Unity references and local Mono")
    def test_phase_and_stagger_timelines(self):
        refs = Path(AUDIT).resolve() / "ire-audit"
        # Only pure timing code precedes the MonoBehaviour, which needs Unity's engine.
        timing=(SRC/"BreakMotion.cs").read_text().split("    public sealed partial class BossArt")[0]+"}\n"
        proc=subprocess.run(["docker","run","--rm","--pull=never","-i","--network","none",
             "--cap-drop","ALL","--read-only","--security-opt","no-new-privileges","--tmpfs","/tmp:rw,size=40m",
             "-v",f"{refs}:/refs:ro","-v",f"{SRC}:/src:ro",IMAGE,"sh","-ec",
             "cat >/tmp/test.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; "
             "mcs -out:/tmp/test.exe -r:/refs/UnityEngine.dll /tmp/test.cs /src/Awakening.cs "
             "/src/StrikePlan.cs /src/Combinations.cs; mono /tmp/test.exe"],
             text=True,input=PROBE+timing.replace('using UnityEngine;', ''),capture_output=True,timeout=90)
        self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
        self.assertIn("49 transitions, 5929 frames and 3 stagger windows passed",proc.stdout)
