"""Run the actual C# pacing code with extracted clip events. This is a timing model,
not a Unity hit test. No movement, queuing or stamina benefit is assumed."""
import json, math, os, subprocess, sys, tempfile
from pathlib import Path
from collections import defaultdict
# --stress budgets 320 ms plus two frames for touch sampling and rendering.
if sys.argv[1:] not in ([], ['--stress']):
 raise SystemExit("usage: measure_timing.py [--stress]")
stress = bool(sys.argv[1:])
reaction, frames = (.32, 2) if stress else (.28, 1)
home=Path(__file__).resolve().parent
s=json.loads((home/'beats67.json').read_bytes())
cs="""using System;
using System.Globalization;
using Ire;
class SampleTiming{
    static void Sample(int family,int state,double blend,double skip,int path,int actor=0){
        var source=RematchScore.Plan(family,state).ForActor(actor);
        if(source.Rate<=0f || source.Duration<=0 || source.Rate==1)throw new Exception("missing attack");
        foreach(int fps in new int[]{30,45,60}){
            // Include a late first frame and one lost frame every 17 frames.
            for(int offset=0;offset<4;offset++){
                double delay=offset==0?0:offset==1?.5/fps:offset==2?1.0/fps:2.0/fps;
                double t=delay,local=skip+delay,first=0,second=0;
                var plan=source.Enter((float)local);
                for(int n=0;n<1000;n++){
                    float speed=plan.StepRate((float)local,t<blend);
                    if(speed>1.301f || speed<.419f)throw new Exception("unsafe speed");
                    double frame=(n%17==8 && offset==3?2.0:1.0)/fps;
                    t+=frame;local+=speed*frame;
                    if(first==0 && local>=plan.Contact){
                        if(speed!=1f)throw new Exception("first hit rate");
                        first=t;
                    }
                    if(plan.Second>0 && local>=plan.Second){
                        if(speed!=1f)throw new Exception("second hit rate");
                        second=t;
                    }
                    if(first!=0 && (plan.Second==0||second!=0))break;
                }
                if(first<=0 || (plan.Second>0&&second<=0))throw new Exception("missing contact");
                Console.WriteLine("{0},{1},{2},{3},{4},{5},{6},{7},{8}",family,state,fps,offset,first,delay,second,actor,path);
            }
        }
    }
    static void Main(){
        CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
"""
for family,ids in s['groups'].items():
 for uid in ids:cs+=f'if(RematchScore.Family({uid})!={family})throw new Exception();\n'
for f,k,*a in s['records']:
 entries=s['transitions'][f'{f}:{k}']
 assert entries
 for i,(blend,skip,name) in enumerate(entries+[[0,0,'forced']]):
  cs+=f'Sample({f},{k},{blend},{skip},{i});\n'
  if f==547 and k==-1953170594:
   cs+=f'Sample({f},{k},{blend},{skip},{i},183547);\n'
cs+='}}'

src=home.parent/'baked101'/'expansion'
with tempfile.TemporaryDirectory(dir=home) as tmp:
 Path(tmp,'SampleTiming.cs').write_text(cs)
 res=subprocess.check_output(['docker','run','--rm','--network','none','--read-only','--tmpfs','/tmp:rw,size=30m','--cap-drop','ALL','-v',tmp+':/test:ro','-v',str(src)+':/src:ro','-w','/tmp',os.environ.get('IRE_MONO_IMAGE','ire-standalone-mono:49'),'sh','-ec','mcs -out:Time.exe /test/SampleTiming.cs /src/RematchScore.cs && mono Time.exe'],text=True)
cases=0; mins=defaultdict(lambda:10000);smallest=[100.,100.];gaps=[];fast=[];neutral=defaultdict(lambda:10000);latencies=[.05,.085,.12]
for row in res.splitlines():
 family,state,fps,offset,first,entry,second,actor,path=map(float,row.split(','))
 smallest=min([smallest,[first-entry,first]])
 if second:
  (fast if actor else gaps).append(second-first)
 for name,versions in s['dodge'].items():
  # Use the longest uninterruptible backstep and latest invulnerability start.
  recovery=max(v[1] for v in versions)
  start=max(v[1]*v[2] for v in versions)
  for points in (0,50,100):
   evade=.2+points*.003
   for latency in latencies:
    # Count the full range of button times that still work across the
    # input sampling interval, after the budget for human reaction time.
    def window(t,show):
     earliest=max(show+reaction,t-start-evade-latency+.002)
     latest=t-start-latency-frames/fps-.002
     return math.ceil(1000*earliest),math.floor(1000*latest)
    a,b=window(first,entry)
    if second:
     # Learn the two beats of the same committed jump from its start.
     # A standstill double dodge requires planning both taps on the fast VI variant.
     c,d=window(second,entry if actor else first)
     # Allow the entire backstep to finish before the next input.
     span=min(b-a,d-c,(d-a-math.ceil(1000*(recovery+frames/fps)))//2)
    else: span=b-a
    if actor:
     neutral[points]=min(neutral[points],span)
     if points>=50: assert span>= (50 if stress else 85),(row,name,points,latency,a,b,span)
    else:
     mins[points]=min(mins[points],span)
     assert span>=(80 if stress else 120),(row,name,points,latency,a,b,span)
    cases+=1
print('PASS',len(s['records']),'changed attack timings,',len(res.splitlines()),'frame traces,',cases,'weapon / shard / latency cases.')
print('Smallest modeled tap margin (ms total) at 0/50/100 dodge points:',dict(mins))
assert fast and min(fast)>=.49 and max(fast)<=.602
print('Rift VI Western Shadow jump spacing (ms):',round(min(fast)*1000),'-',round(max(fast)*1000),'modeled double dodge margins:',dict(neutral))
print('Minimum clip entry to first hit (ms):',round(smallest[0]*1000),'double-cut spacing (ms):',round(min(gaps)*1000),'-',round(max(gaps)*1000))
print('Assumptions:',round(1000*reaction),'ms reaction,', frames,'extra frame(s), 50/85/120 ms input, 30/45/60 fps, 7 weapons, no movement. Contact onset only.')
