"""Exercise the two wardens' shared timer and independent attack cursors in Mono."""
import os
from pathlib import Path
import subprocess
import unittest

SRC = Path(__file__).resolve().parents[1] / "expansion"
AUDIT = os.environ.get("IRE_BOSS_AUDIT_DIR")
IMAGE = os.environ.get("IRE_BOSS_MONO_IMAGE")

CHECK = r"""
using System;
using System.Collections.Generic;
using UnityEngine;
using Ire;
using Move=Ire.StrikePlan.Move;
class VerifyCourt {
    static void Assert(bool ok,string why){if(!ok)throw new Exception(why);}
    static void Cadence(int hz) {
        var clock=new CourtClock();
        Assert(clock.Stage==0&&!clock.Frozen(false,true)&&clock.Frozen(true,true),"wrong entrance");
        int active=0,frame=0;
        for(int j=0;j<hz*310;j++){
            bool playing=j%(hz*5)<hz*4;
            int stage=clock.Stage;
            clock.Advance(frame,1f/hz,playing);
            float first=clock.Remaining;
            clock.Advance(frame,1f/hz,playing);
            Assert(clock.Remaining==first,"double tick");
            frame++;
            if(playing)active++;
            else Assert(stage==clock.Stage,"pause advanced clock");
            int expected=active/(10*hz)%3;
            Assert(clock.Stage==expected,"phase boundary "+hz+" "+active+" "+clock.Stage);
            Assert(clock.Frozen(false,true)==(expected==1),"wrong crown window");
            Assert(clock.Frozen(true,true)==(expected==0),"wrong veil window");
            Assert(!clock.Frozen(false,false)&&!clock.Frozen(true,false),"sealed survivor");
        }
    }
    static void Books(int phase){
        int per=10+phase*3+(phase==2?1:0);
        Assert(StrikePlan.Deck(12,phase)==2*per,"book size");
        var all=new HashSet<Move>();
        foreach(bool veil in new[]{false,true}){
            var ai=new Tactics();
            var book=new HashSet<Move>();
            for(int i=0;i<per;i++){
                Move card=StrikePlan.Select(12,phase,CourtClock.Slot(i,veil));
                Assert(book.Add(card)&&all.Add(card),"repeated sequence "+card);
            }
            for(int k=0;k<4;k++){
                var seen=new HashSet<Move>();
                for(int j=0;j<per;j++){
                    int step=CourtClock.Slot(j+k*per,veil);
                    var to=Vector3.forward*(j%3==0?1.75f:6.6f);
                    Move m=ai.Choose(12,phase,step,veil,to,k,12);
                    if(j%3==0){
                        ai.Interrupt();
                        m=ai.Choose(12,phase,step,veil,to,k,12);
                    }
                    Assert(book.Contains(m)&&seen.Add(m),"wrong actor or reused move "+m);
                    ai.Complete();
                }
                Assert(seen.SetEquals(book),"starved "+phase);
            }
            var reach=new HashSet<Move>();
            for(int j=0;j<4;j++){
                var follow=StrikePlan.PursuitMove(12,veil,CourtClock.Slot(j,veil));
                Assert(reach.Add(follow)&&StrikePlan.FarMove(follow),"pursuit");
            }
        }
    }
    static void Main(){
        foreach(int hz in new[]{10,15,24,30,60,90,120})Cadence(hz);
        for(int i=0;i<3;i++)Books(i);
        for(int i=61;i<170;i++)for(int j=1;j<160;j++){
            float nominal=i/100f,other=j/100f;
            float actual=CourtClock.Separate(nominal,other);
            Assert(actual>=nominal&&Math.Abs(actual-other)>=.54999f,"overlap");
            if(Math.Abs(nominal-other)>.55001f)Assert(actual==nominal,"needless delay");
        }
        Console.WriteLine("Crown and Veil passed independent 10 / 13 / 17 move books, pauses, switches, protection and solo finishes.");
    }
}
"""

@unittest.skipUnless(IMAGE and AUDIT, "Requires local Unity references and Mono")
class CourtDuel(unittest.TestCase):
    def test_dual_clock_and_both_books(self):
        refs = Path(AUDIT).resolve() / 'ire-audit'
        result = subprocess.run([
            'docker','run','--pull=never','-i','--rm','--network','none',
            '--read-only','--cap-drop','ALL','--security-opt','no-new-privileges',
            '--tmpfs','/tmp:rw,size=48m','-v',f'{refs}:/refs:ro','-v',f'{SRC}:/src:ro',
            IMAGE,'sh','-ec','cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; '
            'mcs -out:/tmp/check.exe -r:/refs/UnityEngine.dll /tmp/check.cs /src/CourtClock.cs '
            '/src/StrikePlan.cs /src/Combinations.cs /src/Tactics.cs; mono /tmp/check.exe'
        ],text=True,input=CHECK,capture_output=True,timeout=90)
        self.assertEqual(0,result.returncode,result.stdout+result.stderr)
        self.assertIn("Crown and Veil passed",result.stdout)
