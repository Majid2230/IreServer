using System;
using Ire;
using UnityEngine;
class TestRiftPairs {
 static void Check(bool ok,string label){if(!ok)throw new Exception(label);}
 static Vector3 Z=Vector3.forward,X=Vector3.right,O=Vector3.zero;
 static float[] height={3.6f,3.85f,4.85f,3.25f,4.4f};
 static int minOpen=72,minArc=72,largestDeviation=0;
 static int traces,escapes,pairs;
 static float min=1,max;
 static float Tick(float dt,StrikePlan p,bool toRecovery){
    BeatClock c=new BeatClock();
    float time=0;int contacts=0;
    for(int i=0;i<256;i++){
        time+=dt;
        var e=c.Advance(dt,p.warning,true);
        if(e==BeatClock.Event.Land){
            contacts++;
            Check(c.Frames>=4&&c.Time==p.warning,"Early contact");
            if(!toRecovery)return time;
        }
        if(c.Time>=p.warning+p.recovery){Check(contacts==1,"Contacts");return time;}
    }
    throw new Exception("Hung");
 }
 static bool Free(StrikePlan a,StrikePlan b,Vector3 pos){
     return !a.Hits(pos)&&!b.Hits(pos);
 }
 // Look for a roll with clearance on BOTH sides of its endpoint that
 // avoids both attack zones. No i-frames, turning or path through the body.
 static bool Out(StrikePlan a,StrikePlan b,Vector3 t){
    int open=0,nearest=72,run=0,longest=0;
    for(int k=0;k<72;k++){
        var dir=Z*(float)Math.Cos(Math.PI*k/36)+X*(float)Math.Sin(Math.PI*k/36);
        float travel=Mathf.Clamp(-Vector3.Dot(t,dir),0,2.6f);
        if((t+dir*travel).magnitude<1.06f){run=0;continue;}
        if(Free(a,b,t+dir*2.36f)&&Free(a,b,t+dir*2.48f)&&Free(a,b,t+dir*2.6f)){
            open++;run++;
            longest=Math.Max(longest,run);
            nearest=Math.Min(nearest,Math.Abs(Math.Min(k,72-k)-18));
        }else run=0;
    }
    minOpen=Math.Min(minOpen,open);
    minArc=Math.Min(minArc,longest);
    largestDeviation=Math.Max(largestDeviation,nearest*5);
    // Preserve the original point-blank perpendicular roll. At intermediate
    // distances test analog steering through a continuous 20-degree arc.
    return open>=6&&longest>=5&&nearest*5<=(t.z<1.11f?0:t.z<1.75f?10:25);
 }
 static System.Collections.Generic.IEnumerable<float> Approach(int id){
    // Five-centimetre spacing from point-blank contact to the far edge.
    for(int cm=110;cm<=Math.Round(100*StrikePlan.ContactRange(id));cm+=5)
        yield return cm/100f;
 }
 static void Main(){
    foreach(int form in new[]{10,11,12,30,13,14}){
        bool veil=form==30;
        int id=veil?12:form, actor=veil?181018:181000+id;
        for(int phase=0;phase<=StrikePlan.FinalStage(id);phase++){
            int count=0;
            for(int k=veil?1:0;k<StrikePlan.Deck(id,phase);k+=id==12?2:1){
                var move=StrikePlan.Select(id,phase,k);
                foreach(int hand in new[]{-1,1})foreach(float r in Approach(id)){
                    float reach=2.15f+height[id-10]*.336f;
                    var t=Z*r;
                    var a=new StrikePlan();
                    a.SetFor(id,veil,move,0,phase,O,t,reach,hand);a.Tune(id,phase,false);
                    float initial=a.warning,rest=a.recovery;
                    a.PairTiming(actor,false);
                    Check(!a.Twin&&a.warning==initial&&a.recovery==rest,"Excluded fight");
                    a.PairTiming(181004,true);
                    Check(!a.Twin&&a.warning==initial&&a.recovery==rest,"Earlier fight");
                    a.PairTiming(actor,true);
                    if(!a.Link)continue;
                    Check(!a.ReaimNext()&&a.melee&&a.power>0&&a.warning<=.7001f&&a.warning>=.67f,"Opening");
                    var b=new StrikePlan();
                    b.SetFor(id,veil,move,1,phase,a.origin,a.prey,reach,hand);b.Tune(id,phase,false);
                    b.PairTiming(actor,true);
                    Check(b.Twin&&!b.Link&&b.melee&&b.power>0&&b.motion!=a.motion&&b.recovery>=.44f,"Second "+form+" "+move);
                    Check(a.Hits(t)&&b.Hits(t),"Facing threat missing "+move+" "+r);
                    Check(Out(a,b,t),"No 2.48 m escape "+form+" "+move+" "+r+" "+hand);
                    escapes++;
                    if(r!=1.10f||hand!=1)continue;
                    pairs++;count++;
                    Console.WriteLine("Pair "+form+" "+phase+" "+move+" "+a.motion+" "+b.motion+" "+Math.Round(a.warning*1000)+" "+Math.Round((a.recovery+b.warning)*1000));
                    foreach(int fps in new[]{24,30,45,60,90,120}){
                        float dt=1f/fps;
                        float first=Tick(dt,a,false);
                        float gap=Tick(dt,a,true)-first+Tick(dt,b,false);
                        Console.WriteLine("Trace "+form+" "+phase+" "+move+" "+fps+" "+Math.Round(first*1000000)+" "+Math.Round(gap*1000000));
                        min=Math.Min(gap,min);max=Math.Max(gap,max);
                        Check(gap>=.49f&&gap<=.62f,"Spacing "+gap);
                        traces++;
                    }
                    var cut=new BeatClock();
                    BeatClock.Event e=BeatClock.Event.Waiting;
                    for(int i=0;i<40&&e==BeatClock.Event.Waiting;i++)e=cut.Advance(1f/60,b.warning,i<6||i>14);
                    Check(e==BeatClock.Event.Cancel,"Hit during camera cut");
                }
            }
            Check(count>0,"Unreachable pair in deck "+form+" phase "+phase);
        }
    }
    Console.WriteLine("Fewest open directions out of 72: "+minOpen+"; minimum arc in degrees: "+(minArc-1)*5+"; largest steering correction: "+largestDeviation);
    Console.WriteLine("PASS "+pairs+" phase/move combinations, "+escapes+" clearance checks, "+traces+" frame traces, "+Math.Round(min*1000)+" to "+Math.Round(max*1000)+" ms.");
 }
}
