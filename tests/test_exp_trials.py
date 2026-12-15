"""Check success, failure, pooling and both orientations across all fight phases."""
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
using R=Ire.BossTrial.Rite;
class Play {
    static void Assert(bool condition,string msg){if(!condition)throw new Exception(msg);}
    static int count,impacts;
    static void Main(){
        var seen=new HashSet<R>();
        foreach(int hz in new[]{30,60})for(int id=0;id<30;id++) for(int phase=0;phase<3;phase++)for(int side=-1;side<=1;side+=2){
            if(id==12){Assert(!BossTrial.Applies(id,181012),"court");continue;}
            var a=new StrikePlan();var g=new BossTrial();
            var p=new Vector3(21,1,11);var f=new Vector3(.8f,0,.6f);var x=new Vector3(.6f,0,-.8f);
            var start=p+f*2.94f;
            for(int success=0;success<=1;success++){
                g.Begin(id,phase,side,p,start);seen.Add(g.kind);
                bool good=success>0;Vector3 player=start;
                for(int b=0;b==0||b<a.beats;b++){
                    g.Plan(a,b,player);
                    var name=g.kind+" "+b+" "+phase;
                    Assert(a.beats>=2&&a.beats<=3&&a.warning>=1&&a.beat==b,name);
                    Assert((a.power>0)==(a.count>0)&&a.count<=6,"zones "+name);
                    for(int j=0;j<a.count;j++){
                        var z=a.zones[j];
                        Assert(z.Contains(z.Point(.5f,.5f)),"center "+name);
                        Assert(!z.Contains(z.Point(.5f,1)),"edge "+name);
                        impacts++;
                    }
                    Assert(!a.Hits(p+f*31),"far");
                    var clock=new BeatClock();
                    int frames=(int)Math.Ceiling((a.warning-.000001)*hz);
                    for(int t=1;t<=frames;t++){
                        var cue=clock.Advance(1f/hz,a.warning,true);
                        Assert(cue==(t<frames?BeatClock.Event.Waiting:BeatClock.Event.Land),"clock "+hz+" "+name+" "+t);
                        float u=clock.Time/a.warning;
                        player=good?start:p+f*4.67f;
                        bool strike=false;
                        if(good)switch(g.kind){
                            case R.FalseScent:player=b==0?g.lights[0]:p+f*2.1f-x*side*2.28f;break;
                            case R.Cord:player=b==0?g.lights[1]:start;strike=b==1;break;
                            case R.Fault:player=b==2?g.lights[0]:start+x*side*(b==0?2.4f:-1.5f);break;
                            case R.Wick:player=g.lights[0];break;
                            case R.Bramble:player=g.lights[g.score==0?1:2];break;
                            case R.Hook:player=b==0?g.lights[0]:p+f*2.18f;break;
                            case R.Watch:player=b==0?g.lights[0]:start;strike=b==1;break;
                            case R.Scales:player=g.lights[g.score];break;
                            case R.Severance:player=b==0?start:g.lights[0];strike=b==0;break;
                            case R.Chime:player=b==0?p+f*1.52f:g.lights[0];break;
                            case R.Nightfall:player=p+f*(2.46f+b*1.48f);break;
                            case R.Quarry:player=b==1?p+f*3-x*side*1.68f:g.lights[0];break;
                            case R.Lanterns:case R.Stars:case R.Hunger:player=g.lights[g.score];break;
                            case R.Sounding:case R.Noon:player=p+f*(b==1?5.64f:2.37f);break;
                            case R.Rampart:if(b==1)player=g.lights[0];break;
                            case R.Footsteps:if(b==0)player=start+x*3.6f*u;break;
                            case R.Silence:strike=true;break;
                            case R.Brand:player=p+f*(b==0?2.35f:5.4f);break;
                            case R.NineSparks:case R.Crucible:case R.Vows:case R.Sun:player=g.lights[0];break;
                            case R.Comet:player=b==0?p+x*2.1f:g.lights[0];break;
                            case R.Salt:player=b==0?p+(g.lights[0]-p)*1.45f:start-x*side*2.21f;break;
                            case R.Hearth:player=g.lights[0];strike=b==1;break;
                        }
                        if(!good&&g.kind==R.Listening)player+=x*(t%2)*2.27f;
                        if(!good&&g.kind==R.Sounding)player=p+f*4.1f;
                        if(!good&&g.kind==R.Salt)player=start-x*side*2.6f;
                        g.Sample(player,clock.SampleTime,u,strike);
                        if(g.won)break;
                    }
                    g.Resolve(a,player,false);
                    if(g.won)break;
                }
                Assert(g.won==good,"result "+g.kind+" "+phase+" "+side+" "+good);
                g.Reset();Assert(!g.won&&!g.active&&g.marks==0,"pooled state");count++;
            }
        }
        Assert(seen.Count==29&&!BossTrial.Applies(1,182001),"coverage");
        // Torv targets where the second step ended. Two short steps are
        // insufficient for the last ring. Guard is a separate valid answer.
        var torv=new BossTrial();var ring=new StrikePlan();
        var outwards=Vector3.forward*4.55f;
        var inside=Vector3.forward*2.37f;
        torv.Begin(1,0,1,Vector3.zero,inside);
        torv.Plan(ring,0,inside);torv.Resolve(ring,inside,false);
        torv.Plan(ring,1,inside);torv.Resolve(ring,outwards,false);
        torv.Plan(ring,2,outwards);torv.Resolve(ring,inside,false);
        Assert(!torv.won&&ring.Hits(inside),"short dodge must be hit");
        torv.Resolve(ring,inside,true);
        Assert(torv.won,"guard counters the third strike");
        Console.WriteLine("Verified "+count+" cases and "+impacts+" damage zones");
    }
}
"""

@unittest.skipUnless(image and audit, 'Requires local Unity and Mono')
class Trials(unittest.TestCase):
    def test_every_signature_counter_and_miss(self):
        refs = Path(audit).resolve()/'ire-audit'
        p = subprocess.run(['docker','run','--pull=never','-i','--rm','--network','none',
            '--read-only','--cap-drop','ALL','--security-opt','no-new-privileges',
            '--tmpfs','/tmp:rw,size=40m','-v',f'{refs}:/refs:ro','-v',f'{source}:/src:ro',
            image,'sh','-ec','cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; '
            'mcs -out:/tmp/check.exe -r:/refs/UnityEngine.dll /tmp/check.cs /src/StrikePlan.cs /src/Combinations.cs /src/BossTrial.cs; '
            'mono /tmp/check.exe'],text=True,input=probe,capture_output=True,timeout=90)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        self.assertIn('Verified 696 cases',p.stdout)
