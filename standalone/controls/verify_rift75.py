"""Sample the production timings with measured 2.5.1 controller entries and contact events."""
from pathlib import Path
import json,math,os,subprocess,tempfile,collections
home=Path(__file__).resolve().parent
traces=json.loads((home/'beats75.json').read_text())
dodges=json.loads((home/'beats67.json').read_text())['dodge']
src=home.parent/'baked106'/'expansion'
cs="""using System;
using System.Globalization;
using Ire;
class Probe{
 static void Check(int id,int state,bool second,float skip,float blend,float first,float last,float[] hits){
  var orig=RematchScore.Plan(RematchScore.Family(id),state).ForActor(id);
  var b=RiftPatterns.Timing(id,state,second);
  if(Math.Abs(first-b.Contact)>.0001 || Math.Abs(b.RecoverAt-last-.15f)>.0001)throw new Exception("wrong event");
  if(RiftScore.Pursue(id) && first>.785f && Math.Abs(b.Rate-1.2f*(orig.Rate>0?orig.Rate:1))>.001)throw new Exception("tempo");
  int deep=(b.Second>0f?1:0);
  foreach(int fps in new int[]{30,45,60}){
   for(int phase=0;phase<4;phase++){
    float delay=(phase==3?2f:phase*.5f)/fps,t=delay,x=skip+delay;
    var plan=b.Enter(x);float found=-1,end=-1;
    for(int k=0;k<1500 && x<b.Duration;k++){
     float step=(phase==3 && k%17==8?2f:1f)/fps;
     float v=plan.StepRate(x,t<blend),y=x+v*step;
     if(v<.419f||v>1.393f)throw new Exception("rate");
     foreach(float contact in hits)if(x<=contact && y>contact && v!=1f)throw new Exception("contact "+id+"/"+state+" "+v);
     if(x>=first && x<=last && v!=1f && !(deep>0&&x>=plan.Rest&&x<plan.Second-.10f))throw new Exception("tail");
     if(x<=first && y>first)found=t+step;
     if(deep>0 && x<=b.Second && y>b.Second)end=t+step;
     t+=step;x=y;
    }
    if(found<0 && skip+delay<=first)throw new Exception("missing hit "+id);
    Console.WriteLine("T,{0},{1},{2},{3},{4},{5},{6},{7},{8},{9}",id,state,fps,found,end,delay,plan.Rate,skip,second?1:0,deep);
   }
  }
 }
 static void Main(){
  CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
  foreach(int id in new int[]{183510,183511,183512,183531,183547,183548}){
   foreach(int a in new int[]{0,1,2}){
    int chain=RiftPatterns.Choose(id,0,a);
    for(int b=0;b<6;b++){
     int next=RiftPatterns.Choose(id,chain,b);
     if(next==chain&&id!=183548)throw new Exception("duplicate");
    }
    int pending=chain;
    while(pending>0){
     int state=RiftPatterns.Next(id,ref pending);
     Console.WriteLine("C,{0},{1},{2},{3}",id,chain,state,pending);
    }
   }
  }
"""
by={}
for k,x in traces.items():
 i=int(k[:6]);state=x['state']
 by[i,state]=(k,x)
 for phase in range(2 if i in (183510,183511,183512,183531) else 1):
  for blend,skip in {(0.,0.),(.115,0.),*map(tuple,x['entry'])}:
   cs+=f"Check({i},{state},{str(bool(phase)).lower()},{blend}f,{skip}f,{x['contact']}f,{x['end']}f,new float[]{{"+','.join(f'{t}f' for t in x['hits'])+'});\n'
cs+='}}'
with tempfile.TemporaryDirectory(dir=home) as tmp:
 Path(tmp,'test.cs').write_text(cs)
 out=subprocess.check_output(['docker','run','--rm','--network','none','--read-only','--tmpfs','/tmp:rw,size=30m','--cap-drop','ALL','-v',tmp+':/test:ro','-v',str(src)+':/src:ro','-w','/tmp',os.environ.get('IRE_MONO_IMAGE','ire-standalone-mono:49'),'sh','-ec','mcs -out:Time.exe /test/test.cs /src/RematchScore.cs /src/RiftScore.cs /src/RiftPatterns.cs && mono Time.exe'],text=True)
combos=set(); samples=checks=0; margin=999; tight=999;gaps=[]; short=set()
for line in out.splitlines():
 tag,*nums=line.split(',')
 if tag=='C':
  i,c,s,r=map(int,nums);k,e=by[i,s]
  combos.add((i,c))
  assert e['contact']>=.7849
  if r:assert e['end']+.32+.10<e['exit'],(k,e)
  continue
 i,s,fps,t,end,delay,rate,skip,ph,double=map(float,nums)
 k,e=by[i,s]
 samples+=1
 if t<=0 or e['contact']-skip<.7849:
  assert rate<=1.0001,(k,rate)
  short.add(k)
  continue
 if double:gaps.append(end-t)
 for moves in dodges.values():
  recovery=max(a[1] for a in moves)
  start=max(a[1]*a[2] for a in moves)
  for points in (0,50,100):
   for latency in (.05,.085,.12):
    def window(t):
     return (math.ceil(1000*max(delay+.32,t-start-(.2+.003*points)-latency+.002)),
             math.floor(1000*(t-start-latency-2/fps-.002)))
    a,b=window(t)
    assert b-a>=80,(line,k,points,latency,a,b)
    margin=min(margin,b-a);checks+=1
    if double and points>=50:
     c,d=window(end)
     span=min(b-a,d-c,(d-a-math.ceil(1000*(recovery+2/fps)))//2)
     assert span>=50,(line,k,span)
     tight=min(tight,span)
assert min(gaps)>=.49 and max(gaps)<=.602 and len(combos)==16
print('PASS',len(combos),'actor sequences,',len(traces),'states,',sum(len(d['hits']) for d in traces.values()),'contact events,',samples,'frame traces,',checks,'dodge checks')
print('Minimum modeled tap window',margin,'ms. Western double',round(1000*min(gaps)),round(1000*max(gaps)),'ms, margin at 50+ points',tight,'ms.')
print(len(short),'states have short native contacts or skipped openings. These were checked for no acceleration, not rated as fresh tells.')
