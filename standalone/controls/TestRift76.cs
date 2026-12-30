using System;
using Ire;
using UnityEngine;
class TestRift76 {
 static void Main(){
  if(RiftBalance.CommittedRate(181000,4000,0,1,0,.49f,false)!=4000 ||
     RiftBalance.DrawnRate(181000,4000,0,1,.65f,false)!=5680 ||
     RiftBalance.CommittedRate(181000,4000,0,1,0,.65f,false)!=6868 ||
     RiftBalance.CommittedRate(181000,4600,0,1,0,.76f,true)!=RiftBalance.ImpactRate(181000,4600,0,1,0,.76f,true) ||
     RiftBalance.CommittedRate(182000,4000,0,1,0,.65f,false)!=4000 ||
     RiftBalance.CommittedRate(181101,4000,0,1,0,.65f,false)!=4000 ||
     RiftBalance.TellLead(.3f,true)!=.3f || RiftBalance.TellLead(.7f,true)!=.53f ||
     RiftBalance.TellLead(.8f,false)!=.66f)throw new Exception("Rift windup or damage scope");
  int strengthened=0,checks=0;
  int updated=0;
  if(StrikePlan.Difficulty(29,182912)!=14 || StrikePlan.Difficulty(28,182911)!=10 ||
     StrikePlan.Difficulty(17,181155)!=14)throw new Exception("Bounty pace");
  for(int stage=0;stage<3;stage++){
   int length=StrikePlan.Deck(29,stage,14);
   for(int pos=0;pos<length;pos++){
    var move=StrikePlan.Select(29,stage,pos,14);
    for(int beat=0;beat<16;beat++){
     var p=new StrikePlan();
     p.SetFor(29,false,move,beat,stage,Vector3.zero,Vector3.forward*3f,3.65f,1);
     p.Tune(14,stage,false);
     int rate=RiftBalance.HunterRate(182912,p.power,beat,p.beats,p.warning,false);
     if(rate<p.power||rate>Math.Max(p.power,7000)||
        RiftBalance.HunterRate(182911,p.power,beat,p.beats,p.warning,false)!=p.power ||
        RiftBalance.HunterRate(182912,p.power,beat,p.beats,.49f,false)!=p.power ||
        RiftBalance.HunterRate(182912,p.power,beat,p.beats,p.warning,true)!=p.power ||
        p.warning<(p.melee?.609f:.699f))throw new Exception("Hunter timing");
     if(rate>p.power)updated++;
     if(beat+1>=p.beats)break;
    }
   }
  }
  if(updated<30)throw new Exception("Missing Hunter moves");
  Console.WriteLine("PASS all three Hunter phases, "+updated+" stronger attack contacts, preserved fast returns and lure.");
  float[] heights={3.5f,4.8f,3.2f,2.9f,4f,4.15f,4.7f,3.4f,4.2f,4.4f,3.6f,3.85f,4.85f,3.25f,4.4f};
  if(RiftBalance.ImpactRate(181014,5000,0,1,2,.50f,false)!=5000 ||
     RiftBalance.ImpactRate(181014,5000,0,2,1,1f,false)!=5000 ||
     RiftBalance.ImpactRate(181014,3000,0,1,1,1f,false)!=3000 ||
     RiftBalance.ImpactRate(181014,5000,1,2,1,.75f,false)!=7250 ||
     RiftBalance.ImpactRate(181014,5000,0,1,0,.75f,true)!=6100 ||
     RiftBalance.ImpactRate(181018,5000,0,1,1,.85f,true)!=5900 ||
     RiftBalance.ImpactRate(181012,5000,0,1,1,.85f,true)!=5000 ||
     RiftBalance.ImpactRate(181017,5000,0,1,1,.9f,false)!=5000)
      throw new Exception("late Rift damage scope");
  int count=0,bell=0,ophir=0,raised=0;
  for(int f=0;f<=15;f++){
   bool veil=f==15;
   int id=veil?12:f,actor=veil?181018:181000+id;
   float reach=2.15f+heights[id]*.336f;
   float decay=RiftBalance.Recovery(actor);
   if(decay<.05f||decay>.10f||id==12&&decay!=.065f)throw new Exception("poise");
   for(int stage=0;stage<=StrikePlan.FinalStage(id);stage++){
    for(int p=veil?1:0;p<StrikePlan.Deck(id,stage);p+=id==12?2:1){
     var move=StrikePlan.Select(id,stage,p);
     bool returning=false;
     for(int k=0;k<20;k++){
      var a=new StrikePlan();
      a.SetFor(id,veil,move,k,stage,Vector3.zero,Vector3.forward*2f,reach,1);
      a.Tune(id,stage,false);a.PairTiming(actor,id>=10&&(k==0||returning));
      int rate=RiftBalance.Finisher(actor,a.power,k,a.beats,stage);
      int impact=RiftBalance.ImpactRate(actor,a.power,k,a.beats,stage,a.warning,false);
      int weight=RiftBalance.CommittedRate(actor,a.power,k,a.beats,stage,a.warning,false);
      if(weight<impact || weight>Math.Max(impact,7000) ||
         (weight!=impact && (a.warning<.5f || impact>=7000 || impact<1500)))
        throw new Exception("Fast or heavy contact changed "+actor);
      if(weight>impact)strengthened++;
      float lead=RiftBalance.TellLead(a.warning,a.melee);
      if(lead>a.warning || lead<Math.Min(a.warning,.53f))throw new Exception("Mistimed cue");
      foreach(int fps in new int[]{30,60}){
       var c=new BeatClock();
       int seen=0;
       for(int frame=0;frame<fps*10;frame++){
        var evt=c.Advance(1f/fps,a.warning,true);
        if(evt==BeatClock.Event.Cancel)throw new Exception("Visible attack cancelled");
        if(evt==BeatClock.Event.Land){
         if(seen<(int)(fps*lead)-1)throw new Exception("Too few visible cue frames");
         checks++;break;
        }
        if(c.Time>a.warning-lead)seen++;
       }
      }
      if(impact<rate || (impact>rate && (a.warning<.75f || k+1!=a.beats || rate<3800)))
        throw new Exception("unsafe follow-up "+actor);
      if(impact!=rate)raised++;
      count++;
      int pct=id==4?8:id==10&&stage>0?6:0;
      int target=(k<2||k+1!=a.beats||a.power>=5500)?a.power:Math.Min(5500,(int)Math.Floor(a.power*(100+pct)/100d+.5));
      if(rate!=target)throw new Exception("unexpected contact "+actor);
      if(rate!=a.power){if(id==4)bell++;else ophir++;}
      if(k+1>=a.beats)break;returning=a.Link;
     }
    }
   }
  }
  if(checks!=count*2 || strengthened==0)throw new Exception("Cues");
  Console.WriteLine("PASS "+checks+" cue clocks at 30 and 60 FPS. Strengthened "+strengthened+" contacts.");
  if(count!=1562||bell==0||ophir==0||raised==0)throw new Exception("incomplete deck");
  Console.WriteLine("PASS "+count+" contacts including "+raised+" heavier windups. Adjusted "+bell+" Bell endings and "+ophir+" later Ophir endings.");
 }
}
