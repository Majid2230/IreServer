"""Exercise the same zone geometry and move books used by the Android client."""
from pathlib import Path
import os
import subprocess
import unittest

source = Path(__file__).resolve().parents[1]/'expansion'
image = os.environ.get('IRE_BOSS_MONO_IMAGE')
audit = os.environ.get('IRE_BOSS_AUDIT_DIR')
probe = r"""
using System;
using System.Collections.Generic;
using UnityEngine;
using Ire;
class Verify {
    static void Check(bool pass,string why){if(!pass)throw new Exception(why);}
    static void Main(){
        var all=new HashSet<StrikePlan.Move>();
        var plan=new StrikePlan();
        var p=new Vector3(-3,1,8);
        var t=p+new Vector3(4,0,-3);
        int steps=0;
        // A hit requires a continuous readable cue. A single frame after a
        // camera cut must not turn a previously hidden attack into a hit.
        foreach(int hz in new[]{30,60}){
            var interrupted=new BeatClock();
            for(int f=1;f<=hz;f++){
                var cue=interrupted.Advance(1f/hz,1f,f!=hz-2);
                Check(cue==(f==hz?BeatClock.Event.Cancel:BeatClock.Event.Waiting),"cut "+hz);
            }
            Check(interrupted.Advance(1f/hz,1f,true)==BeatClock.Event.Recovery,"late hit");
        }
        for(int id=0;id<30;id++)for(int chapter=0;chapter<3;chapter++){
            var set=new HashSet<StrikePlan.Move>();
            for(int turn=0;turn<StrikePlan.Deck(id,chapter)*2;turn++){
                var move=StrikePlan.Select(id,chapter,turn);
                all.Add(move);set.Add(move);
                for(int beat=0;beat==0||beat<plan.beats;beat++){
                    plan.Set(move,beat,chapter,p,t,3.42f,turn%2==0?1:-1);
                    plan.Tune(StrikePlan.Difficulty(id,181101),chapter,false);
                    steps++;
                    foreach(int hz in new[]{30,60}){
                        var clock=new BeatClock();
                        int landed=0;
                        int first=(int)Math.Ceiling((plan.warning-.000001)*hz);
                        float charged=0;
                        for(int f=1;f<=first+hz/3;f++){
                            var cue=clock.Advance(1f/hz,plan.warning,true);
                            charged+=clock.SampleTime;
                            if(cue==BeatClock.Event.Land){
                                landed++;
                                Check(f==first&&clock.Time==plan.warning,"timing "+move+" "+hz+" "+f);
                            }
                        }
                        Check(landed==1&&Math.Abs(charged-plan.warning)<.00001,"repeated or late contact");
                    }
                    Check(plan.warning>=(plan.melee?.61f:.70f)&&plan.recovery>.25f&&plan.beats<=6,"timing "+move);
                    Check(plan.power>0&&plan.count>=1&&plan.count<=6,"power or count "+move);
                    Check(!plan.Hits(p+Vector3.right*30),"remote "+move);
                    for(int j=0;j<plan.count;j++){
                        var z=plan.zones[j];
                        var inside=z.Point(.5f,.5f);
                        Check(z.Contains(inside)&&plan.Hits(inside),"point "+move);
                        Check(!z.Contains(inside+Vector3.up*2),"altitude "+move);
                        Check(!z.Contains(z.Point(.5f,1)),"edge "+move);
                        if(z.Lane){
                            Check(!z.Contains(z.Point(.5f,0))&&!z.Contains(z.Point(1,.5f)),"strip "+move);
                        }else if(z.inner>0)Check(!z.Contains(z.center),"eye "+move);
                        if(!z.Lane&&z.halfAngle<180)Check(!z.Contains(z.Point(0,.7f)),"wedge "+move);
                    }
                }
            }
            bool two=id==0||id==1||id==2||id==5||(id>=18&&id<=24);
            int tier=(id<15?id:id<18?0:id-18)/3;
            int expected=id==12?(chapter==0?20:chapter==1?26:34):tier+(chapter==0?11:chapter==1&&!two?14:18);
            expected+=(id==12?2:1)*(chapter>=(two?1:2)?2:1);
            Check(set.Count>=10,"fewer than ten sequences");
            Check(set.Count==expected,"limited "+id+" "+chapter+" "+set.Count);
        }
        Check(!StrikePlan.Pressure(3,0,2,2,8)&&!StrikePlan.Pressure(12,2,2,2,8)&&
              !StrikePlan.Pressure(3,2,2,3,3)&&!StrikePlan.Pressure(3,2,2,2,.5f)&&
              StrikePlan.Pressure(3,1,2,2,2),"follow-up");
        var counters=new HashSet<StrikePlan.Move>();
        for(int id=0;id<30;id++){
            if(id==12)continue;
            var counter=StrikePlan.Counter(id);
            Check(counters.Add(counter),"shared counter "+id);
            all.Add(counter);
            plan.Set(counter,0,2,p,t,3.34f,1);
            Check(plan.beats==1 && plan.power<=3900 && plan.warning>=.98f && plan.Hits(t),"counter "+id);
        }
        Check(counters.Count==29,"stationary repertoire");
        plan.Set(StrikePlan.Move.Watchpoint,0,2,p,t,3.32f,1);
        Check(plan.Hits(t)&&!plan.Hits(t+Vector3.right*2.5f)&&plan.warning>1&&plan.beats==1,"stationary");
        foreach(StrikePlan.Move m in Enum.GetValues(typeof(StrikePlan.Move)))if(!all.Contains(m))Console.WriteLine("Missing "+m);
        Check(all.Count==Enum.GetValues(typeof(StrikePlan.Move)).Length,"unused move");
        Check(StrikePlan.Select(12,0,0)==StrikePlan.Move.Sentinel &&
              StrikePlan.Select(12,0,1)==StrikePlan.Move.Mourner,"court opening");
        for(int phase=0;phase<3;phase++)for(int turn=0;turn<44;turn++)for(int first=0;first<2;first++){
            bool veil=(turn+first)%2==1;
            var move=StrikePlan.Choose(12,phase,turn,veil);
            Check((move==StrikePlan.Move.Mourner||move==StrikePlan.Move.Icefall||
                   move==StrikePlan.Move.Veil||move==StrikePlan.Move.Trine||move==StrikePlan.Move.GlassChoir||move==StrikePlan.Move.WinterVigil||
                   move==StrikePlan.Move.SnowBlind||move==StrikePlan.Move.BlueVow||
                   move==StrikePlan.Move.WhiteThrone||move==StrikePlan.Move.LastVigil||
                   move==StrikePlan.Move.SilkDraw||move==StrikePlan.Move.WingClip||move==StrikePlan.Move.ShadowPin||
                   move==StrikePlan.Move.ScissorRush||move==StrikePlan.Move.StormEye||move==StrikePlan.Move.SickleStep||
                   move==StrikePlan.Move.TwinReef||move==StrikePlan.Move.WinterCourt||move==StrikePlan.Move.RimeLoom)==veil,"handoff");
        }
        // Partial contexts are deterministic, but path changes must affect
        // viable choices. Count untouched and adaptive cards separately.
        int altered=0,considered=0;
        var responses=new Tactics();
        var here=Vector3.forward*3;
        Check(Tactics.Read(here*2,here,0)==Tactics.Intent.Retreat,"retreat");
        Check(Tactics.Read(here*.5f,here,0)==Tactics.Intent.Pressure,"press");
        Check(Tactics.Read(here+Vector3.right*2,here,0)==Tactics.Intent.FlankRight,"right flank");
        Check(Tactics.Read(here-Vector3.right*2,here,0)==Tactics.Intent.FlankLeft,"left flank");
        Check(Tactics.Read(here,here,2)==Tactics.Intent.Camp,"stationary");
        for(int id=0;id<30;id++){
            responses.Reset();
            int before=altered;
            for(int phase=0;phase<=StrikePlan.FinalStage(id);phase++)for(int side=0;side<(id==12?2:1);side++){
                var attempts=new Tactics();
                var seen=new HashSet<StrikePlan.Move>();
                int count=Tactics.Count(id,phase);
                for(int j=0;j<count;j+=id==12?2:1){
                    var first=attempts.Choose(id,phase,0,side>0,here,0);
                    Check(seen.Add(first),"interrupt trapped "+id+" "+phase+" "+side);
                    attempts.Interrupt();
                }
                // After repeated cancellations, the whole book is still playable.
                seen.Clear();
                for(int j=0;j<count;j++){
                    var picked=attempts.Choose(id,phase,j,id==12&&((j+side)%2!=0),here,0);
                    Check(seen.Add(picked),"lost sequence "+id);
                    attempts.Complete();
                }
            }
            for(int chapter=0;chapter<3;chapter++){
                int n=Tactics.Count(id,chapter);
                for(int loop=0;loop<8;loop++){
                    var seen=new HashSet<StrikePlan.Move>();
                    StrikePlan.Move last=StrikePlan.Move.Watchpoint;
                    for(int i=0;i<n;i++){
                        bool veil=id==12&&((i+loop)&1)!=0;
                        int turn=loop*n+i;
                        var plain=StrikePlan.Choose(id,chapter,turn,veil);
                        Vector3 delta=loop%4==0?here*2.7f:loop%4==1?here*.58f:
                                      loop%4==2?here+Vector3.right*((i%2==0?1:-1)*2.72f):here;
                        float stationary=loop%4==3?3:0;
                        var adaptive=responses.Choose(id,chapter,turn,veil,delta,stationary);
                        // Cancel before contact and retry with the same input.
                        Check(responses.Choose(id,chapter,turn,veil,delta,stationary)==adaptive,"stagger");
                        if(i<(id==12?2:1))Check(adaptive==plain,"showcase");
                        if(adaptive!=plain)altered++;
                        considered++;
                        Check(seen.Add(adaptive)&&last!=adaptive,"duplicate "+id+" "+turn);
                        last=adaptive;
                        bool member=false;
                        for(int k=id==12&&veil?1:0;k<n;k+=id==12?2:1)
                            if(StrikePlan.Select(id,chapter,k)==adaptive)member=true;
                        Check(member,"wrong phase or warden "+adaptive);
                        responses.Complete();
                    }
                    Check(seen.Count==n,"starved "+id);
                }
            }
            Check(altered>before,"unresponsive "+id);
        }
        Console.WriteLine("Changed "+altered+" of "+considered+" requests");
        Console.WriteLine("validated "+all.Count+" moves, "+steps+" beats");
    }
}
"""

@unittest.skipUnless(image and audit, 'Requires local Unity and Mono')
class Strikes(unittest.TestCase):
    def test_contact_and_warning_share_a_boundary(self):
        refs = Path(audit).resolve()/'ire-audit'
        p = subprocess.run(['docker','run','--pull=never','-i','--rm','--network','none',
            '--read-only','--cap-drop','ALL','--security-opt','no-new-privileges',
            '--tmpfs','/tmp:rw,size=40m','-v',f'{refs}:/refs:ro','-v',f'{source}:/src:ro',
            image,'sh','-ec','cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; '
            'mcs -out:/tmp/check.exe -r:/refs/UnityEngine.dll /tmp/check.cs /src/StrikePlan.cs /src/Combinations.cs /src/Tactics.cs; '
            'mono /tmp/check.exe'],text=True,input=probe,capture_output=True,timeout=90)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        self.assertIn('validated 351 moves',p.stdout)
