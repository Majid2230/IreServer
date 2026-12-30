using System;
using Ire;

static class TestTrialRules {
    static int checks;
    static void Check(bool ok,string what){
        checks++;
        if(!ok)throw new Exception(what);
    }
    static void Near(float actual,float expected,string what){
        Check(Math.Abs(actual-expected)<.002f,what);
    }
    static void Main(){
        var pair=new TrialRules();
        Check(pair.Lethal(71,3)==1&&pair.held==71,"first lethal");
        Check(pair.Lethal(71,8)==1&&pair.until==13,"same target cannot extend the bond");
        Check(pair.Lethal(72,12.99f)==2&&pair.held<0,"finish together");
        pair.Lethal(88,14);
        Check(!pair.Expired(23.99f)&&pair.Expired(24)&&!pair.Expired(24.1f),"expire once");
        Check(pair.Lethal(71,25)==1&&pair.Lethal(72,35)==1&&pair.held==72,"new window");
        foreach(int fps in new[]{15,24,30,45,60,90,120}) {
            for(int i=0;i<fps*180;i++){
                float t=i/(float)fps;
                var step=(i/(fps*10))%3;
                Check(TrialRules.Dormant(t)==(step==0?1:step==1?0:-1),"10/10/10 relay");
                var range=TrialRules.Band(0,t);
                Check(range>=2.649f&&range<=4.901f,"shrink bounds");
                Near(TrialRules.Band(range+.01f,t),0,"beyond band");
                if(i>0)Check(range<=TrialRules.Band(0,(i-1)/(float)fps),"continuous shrink");
                float age=t-1.35f;
                Check(TrialRules.VisibleHit(age,.45f,t)==(age>=0&&age<.45f),"arming window");
                Check(!TrialRules.VisibleHit(age,.45f,.719f),"unseen floor");
            }
        }
        for(int stage=1;stage<=60;stage++){
            Near(TrialRules.Damage(9999,1000,stage,.5f),stage<=5?350:stage<=10?480:610,"tier ceiling");
            Near(TrialRules.Damage(9999,1000,stage,.17f),40,"simultaneous hits");
            Near(TrialRules.Damage(9999,1000,stage,.35f),140,"follow-up");
            Near(TrialRules.Damage(19,1000,stage,.01f),19,"already light");
        }
        Near(TrialRules.Scale(2,1,5,100,700),250,"defence shape");
        Near(TrialRules.Scale(6,1,5,100,700),700,"defence ceiling");
        Near(TrialRules.Scale(2,2,2,100,700),100,"flat defence");
        Check(Enum.GetValues(typeof(Trial)).Length==22,"all arena rules");
        Console.WriteLine("PASS "+checks+" trial assertions across 15 to 120 FPS, paired kills, initiative, warnings, damage and defence.");
    }
}
