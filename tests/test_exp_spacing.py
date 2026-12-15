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
using System.Text;
using UnityEngine;
using Ire;
using Move=Ire.StrikePlan.Move;
class Range{
 static readonly float[] heights={3.5f,4.8f,3.2f,2.9f,4f,4.15f,4.7f,3.4f,4.2f,4.4f,3.6f,3.85f,4.85f,3.25f,4.4f,4.1f,4.35f,3.4f,4f,4.4f,3.1f,4.25f,3.1f,4.1f,4.55f,3f,4.2f,3.15f,4.1f,4.45f};
 static void Assert(bool b,string fail){if(!b)throw new Exception(fail);}
 static Vector3 Z=Vector3.forward, O=Vector3.zero;
 static int checks,threats,misses,phys,reflect,maxZones;
 static HashSet<string> violations=new HashSet<string>();
 static bool Escape(StrikePlan plan,Vector3 start){
    if(!plan.Hits(start))return true;
    threats++;
    // One timed roll, anywhere around the player, without passing
    // through the boss capsule. Don't depend on invulnerability.
    for(int k=0;k<48;k++){
       double rad=k*Math.PI/24;
       Vector3 direction=new Vector3((float)Math.Sin(rad),0,(float)Math.Cos(rad));
       for(float len=.6f;len<=3.601f;len+=.25f){
          var end=start+direction*len;
          if(end.magnitude<1.07f)break;
          if(!plan.Hits(end) && !plan.Hits(end+direction*.12f) && !plan.Hits(end-direction*.12f))return true;
       }
    }
    return false;
 }
 static void Main(){
   var plan=new StrikePlan();
   for(int id=0;id<30;id++)for(int grade=1;grade<=(id>=15&&id<18?15:1);grade++){
     int actor=id<15?181000+id:id<18?181100+(id-15)*20+grade:182901+id-18;
     int d=StrikePlan.Difficulty(id,actor);
     Assert(d==(id<15?id:id<18?grade-1:id-18),"bad difficulty");
     int old=0;
     for(int phase=0;phase<=StrikePlan.FinalStage(id);phase++){
       int count=StrikePlan.Deck(id,phase,d);
       Assert(count>=10&&count>old,"progression");
       old=count;
       var seen=new HashSet<Move>();
       var shapes=new HashSet<string>();
       int swings=0,far=0,aoe=0;float sum=0;int hits=0;
       var list=new List<string>();
       for(int j=0;j<count;j++){
         var m=StrikePlan.Select(id,phase,j,d);
         Assert(seen.Add(m),"duplicate "+m);
         var sb=new StringBuilder();
         string tag="";
         for(int side=-1;side<=1;side+=2)foreach(float dist in new[]{1.38f,2.6f,3.65f,5.5f,7.8f,9.6f}){
           var t=Z*dist;
           for(int b=0;b==0||b<plan.beats;b++){
             plan.SetFor(id,id==12&&j%2==1,m,b,phase,O,t,2.15f+heights[id]*.336f,side);
             plan.Tune(d,phase,false);checks++;
             Assert(plan.count>0 && plan.count<=6 && plan.power>0 && plan.warning>=(plan.melee?.61f:.7f)&&plan.recovery>.26f,"timing "+m);
             maxZones=Math.Max(maxZones,plan.count);
             if(plan.melee){
               phys++; Assert(plan.count<=2 && !plan.Hits(Z*5.3f),"ranged contact "+m);
               if(plan.count==2)Assert(m==Move.Shears&&b==0,"unexpected split attack");
               else {
                 Assert(plan.Hits(Z*StrikePlan.ContactRange(id)),"outside lock range "+id+" "+m);
                 Assert(plan.Hits(Z*1.1f),"missed close aim "+id+" "+m);
                 Assert(plan.Hits(Z*2.5f+Vector3.right*.2f)&&plan.Hits(Z*2.5f-Vector3.right*.2f),"grazing "+id+" "+m);
               }
             }
             if(plan.ReaimNext())reflect++;
             if(!Escape(plan,t)){misses++;violations.Add(m+" #"+b+" at "+dist);}
             if(side==1 && dist==2.6f){
               tag+=plan.melee?'P':'D';
               if(plan.melee)swings++;
               if(!plan.melee&&plan.Hits(Z*7.2f))far++;
               if(!plan.melee && (plan.count>1 || !plan.zones[0].Lane))aoe++;
               hits++;sum+=plan.warning;
               sb.Append('#');
               for(int k=0;k<plan.count;k++){
                 var z=plan.zones[k];
                 sb.Append(z.center.ToString()+z.axis.ToString()+"/"+z.halfAngle+"/"+z.inner+"/"+z.radius+"/"+z.width);
               }
             }
           }
         }
         shapes.Add(sb.ToString());
         list.Add(m+"."+tag);
       }
       Assert(shapes.Count>=10,"fewer than ten shapes "+actor+" "+phase);
       Assert(swings>=2 && far>0 && aoe>0,"incomplete "+actor+" "+phase+" "+swings+"/"+far+"/"+aoe);
       Console.WriteLine("profile "+actor+" "+id+" "+phase+" "+count+" "+shapes.Count+" "+swings+" "+far+" "+aoe+" "+(sum/hits).ToString("F3")+" "+String.Join(" ",list.ToArray()));
     }
   }
   for(int form=0;form<=30;form++){
     var reach=new HashSet<Move>();
     int id=form==30?12:form;
     for(int j=0;j<4;j++){
        var m=StrikePlan.PursuitMove(id,form==30,id==12?2*j:j);
        Assert(StrikePlan.FarMove(m)&&reach.Add(m),"pursuit "+form+" "+m);
     }
   }
   foreach(var bad in violations)Console.WriteLine("NO ESCAPE "+bad);
   Console.WriteLine("checked "+checks+" beats, "+threats+" threats, "+phys+" physical, "+reflect+" tracking, "+misses+" no escape, "+maxZones+" zones");
   Assert(misses==0,"unsafe zones");
 }
}
"""

@unittest.skipUnless(image and audit, 'Requires local Unity and Mono')
class Spacing(unittest.TestCase):
    def test_mirrored_escape_routes_and_reach(self):
        refs = Path(audit).resolve()/'ire-audit'
        p = subprocess.run(['docker','run','--pull=never','-i','--rm','--network','none',
            '--read-only','--cap-drop','ALL','--security-opt','no-new-privileges',
            '--tmpfs','/tmp:rw,size=40m','-v',f'{refs}:/refs:ro','-v',f'{source}:/src:ro',
            image,'sh','-ec','cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; '
            'mcs -out:/tmp/check.exe -r:/refs/UnityEngine.dll /tmp/check.cs /src/StrikePlan.cs /src/Combinations.cs /src/Tactics.cs; '
            'mono /tmp/check.exe'],text=True,input=probe,capture_output=True,timeout=90)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        self.assertIn('0 no escape',p.stdout)
