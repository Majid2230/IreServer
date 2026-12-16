"""Exercise Edition 57 techniques against actual StrikePlan and Unity primitives."""
import os
from pathlib import Path
import subprocess
import unittest

SRC = Path(__file__).resolve().parents[1] / 'expansion'
AUDIT = os.environ.get('IRE_BOSS_AUDIT_DIR')
IMAGE = os.environ.get('IRE_BOSS_MONO_IMAGE')

PROBE = r"""
using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;
using Ire;
using Move=Ire.StrikePlan.Move;
using Spell=Ire.StrikePlan.Spell;
class Verify {
    static void Check(bool ok,string why){if(!ok)throw new Exception(why);}
    static Vector3 O=Vector3.zero, Z=Vector3.forward, X=Vector3.right;
    static int tests,escapes,flames,waves,parries;
    static StrikePlan p=new StrikePlan();
    // Follow a continuous escape route for the entire chain. Locked beats
    // use the old snapshot, including its original side, after the roll.
    // No parry or invincibility is required. This checks open floor only.
    static bool Evade(Vector3 start,out Vector3 next){
        next=start;if(!p.Hits(start))return true;
        for(int step=0;step<11;step++)for(int i=0;i<32;i++){
            float a=i*Mathf.PI/16f;
            Vector3 dir=X*Mathf.Cos(a)+Z*Mathf.Sin(a);
            var q=start+dir*(.46f+.31f*step);
            if(q.magnitude<1.1f||q.magnitude>11.2f)continue;
            if(p.Hits(q)||p.Hits(q+dir*.14f)||p.Hits(q-dir*.14f))continue;
            Vector3 middle=q-start;
            float k=Mathf.Clamp01(-Vector3.Dot(start,middle)/middle.sqrMagnitude);
            if((start+middle*k).magnitude<1.07f)continue;
            next=q;escapes++;return true;
        }
        return false;
    }
    static void Walk(int id,bool queen,Move m,int stage,int tier,int hand,float range){
        Vector3 hero=Z*range;
        int length=1,weight=0;
        for(int b=0;b<length;b++){
            bool fresh=b==0||p.ReaimNext();
            int direction=fresh&&b%2==1?-hand:hand;
            p.SetFor(id,queen,m,b,stage,O,fresh?hero:p.prey,3.42f,direction);
            p.Tune(tier,stage,false);
            if(b==0)length=p.beats;
            Check(length==p.beats,"inconsistent length "+m);
            Check(p.count>=1&&p.count<=6&&p.power>0,"empty attack "+m);
            if(p.melee)parries++;
            if(p.spell==Spell.Fireline||p.spell==Spell.Breaker){
                if(p.spell==Spell.Fireline)flames++;else waves++;
                for(int i=0;i<p.count;i++)Check(p.zones[i].Lane,"lane FX on disc "+m);
            }
            if(length>=4&&b==1)Check(p.recovery>=.65f,"no middle rest "+m);
            if(length>=5&&b+1==length)Check(p.recovery>=1.25f,"no punish "+m);
            weight+=p.power;
            Vector3 next;
            Check(Evade(hero,out next),"trapped "+m+" beat "+b+" at "+range);
            hero=next;tests++;
        }
        Check(weight<=16000,"excess chain power "+m);
    }
    // Check actual coverage across 1024 floor points, ignoring attack
    // names, spell names, timings, pose choices and zone declaration order.
    static string Footprint(int id,bool queen,Move m,int stage){
        var footprint=new StringBuilder();
        for(int b=0;b==0||b<p.beats;b++){
            p.SetFor(id,queen,m,b,stage,O,Z*3.12f,3.42f,1);
            for(int v=0;v<32;v++){
                uint line=0;
                for(int h=0;h<32;h++)
                    if(p.Hits(X*((h-15.5f)*.4f)+Z*((v-6)*.4f)))line|=1U<<h;
                footprint.Append(line.ToString("X8"));
            }
        }
        return footprint.ToString();
    }
    static void Main(){
        var unique=new HashSet<string>();var learnable=new HashSet<Move>();
        var chosen=new HashSet<Move>();int[] sizes=new int[7];int beats=0;
        for(int rig=0;rig<=30;rig++){
            bool queen=rig==30;int id=queen?12:rig;
            int tier=id>=15&&id<=17?14:StrikePlan.Difficulty(id,181101);
            int last=StrikePlan.FinalStage(id);
            for(int stage=0;stage<=last;stage++){
                int n=StrikePlan.Deck(id,stage,tier),added=0;
                for(int slot=queen?1:0;slot<n;slot+=id==12?2:1){
                    var move=StrikePlan.Select(id,stage,slot,tier);
                    if(move<Move.LanternFord)continue;
                    int idx=(int)move-(int)Move.LanternFord;
                    Check(idx/2==rig&&slot<=(id==12?13:6),"wrong rig or hidden "+move);
                    added++;Check(stage==last||idx%2==0,"early finisher "+move);
                    if(stage==last){
                        Check(unique.Add(Footprint(id,queen,move,stage)),"duplicate zones "+move);
                        Check(learnable.Add(move),"repeat "+move);
                        if(id<15&&idx%2==1){
                            int want=id<5||id==12?4:id<10?5:6;
                            Check(p.beats==want,"Rift progression "+move);
                        }
                        sizes[p.beats]++;beats+=p.beats;
                    }
                    for(int hand=-1;hand<=1;hand+=2)for(int k=0;k<=32;k++)
                        Walk(id,queen,move,stage,tier,hand,1.2f+.27f*k);
                }
                Check(added==(stage==last?2:1),"missing technique "+rig);
                // As in EncounterMotion, a player moving away can force
                // an actual range substitution even when a card was drawn.
                foreach(float r in new[]{1.6f,2.8f,4.8f,7.4f}){
                    var ai=new Tactics();
                    for(int j=queen?1:0;j<n;j+=id==12?2:1){
                        var move=ai.Choose(id,stage,j,queen,Z*r,0,tier);
                        if((StrikePlan.CloseMove(move)&&r>StrikePlan.ContactRange(id))||
                           (j>=2&&r>5.65f&&!ai.CanReach(move)))move=ai.AtRange(id,queen,j);
                        if(move>=Move.LanternFord)chosen.Add(move);
                        ai.Complete();
                    }
                }
            }
        }
        for(int i=1;i<=6;i++)Check(sizes[i]>0,"length missing "+i);
        Check(flames>0&&waves>0&&parries>0,"delivery missing");
        Check(unique.Count==62&&beats==190,"technique coverage");
        Check(chosen.SetEquals(learnable),"unreachable attack");
        Console.WriteLine("62 unique techniques, 190 beats, "+tests+" linked samples, "+escapes+" escapes");
    }
}
"""


@unittest.skipUnless(IMAGE and AUDIT, 'Requires supplied Unity references and Mono')
class Techniques(unittest.TestCase):
    def test_rift_difficulty_coverage_and_dodge_routes(self):
        refs = Path(AUDIT).resolve() / 'ire-audit'
        proc = subprocess.run([
            'docker', 'run', '--rm', '--pull=never', '-i', '--network', 'none',
            '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--tmpfs', '/tmp:rw,size=40m', '-v', f'{refs}:/refs:ro', '-v', f'{SRC}:/src:ro',
            IMAGE, 'sh', '-ec',
            'cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; '
            'mcs -out:/tmp/check.exe -r:/refs/UnityEngine.dll /tmp/check.cs /src/StrikePlan.cs '
            '/src/Combinations.cs /src/Tactics.cs; mono /tmp/check.exe'
        ], text=True, input=PROBE, capture_output=True, timeout=90)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('62 unique techniques, 190 beats', proc.stdout)
