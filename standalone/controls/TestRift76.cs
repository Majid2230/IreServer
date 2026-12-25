using System;
using Ire;
using UnityEngine;
class TestRift76 {
 static void Main(){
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
  if(count!=1562||bell==0||ophir==0||raised==0)throw new Exception("incomplete deck");
  Console.WriteLine("PASS "+count+" contacts including "+raised+" heavier windups. Adjusted "+bell+" Bell endings and "+ophir+" later Ophir endings.");
 }
}
