// Exercise the actual ship assembly. These rules use only the equipment IDs,
// health and stamina fractions and the battle clock, so no Unity scene is needed.
using System;
using System.Reflection;
using Ire;

static class TestAttire {
    const BindingFlags Private = BindingFlags.Instance | BindingFlags.NonPublic;
    static readonly Type Outfit=typeof(Attire).GetNestedType("Outfit",BindingFlags.NonPublic);
    static int cases;
    static void Expect(bool ok,string label) {
        if(!ok)throw new Exception(label);
        cases++;
    }
    static void Near(float value,float expected,string label) {
        Expect(Math.Abs(value-expected)<.0001f,label+" expected "+expected+" got "+value);
    }
    static object Wear(params int[] items) {
        var gear=Activator.CreateInstance(Outfit);
        foreach(int id in items)Outfit.GetMethod("Wear",Private).Invoke(gear,new object[]{id});
        return gear;
    }
    static object Set(int root,int count,int extra) {
        int[] ids=new int[count+1];
        for(int i=0;i<count;i++)ids[i]=root+i*40+30;
        ids[count]=extra;
        return Wear(ids);
    }
    static float Read(object gear,string rule,params object[] args) {
        return (float)Outfit.GetMethod(rule,Private).Invoke(gear,args);
    }
    static float Hit(object gear,bool afflicted,bool down,float roll=100,float parry=100,
                     float hp=1,bool curse=false,bool stun=false) {
        return Read(gear,"Outgoing",hp,afflicted,curse,stun,down,roll,parry);
    }
    static void Jewellery() {
        foreach(int ring in new[]{0,3090240,3090250,3090260,3090570}) {
            var gear=Wear(ring);
            Near(Hit(gear,false,false),1,"unaffected "+ring);
            Near(Hit(gear,true,false),ring==3090250?1.05f:ring==3090260?1.08f:1,"afflicted "+ring);
            Near(Hit(gear,false,true),ring==3090570?1.08f:1,"down "+ring);
        }
        int[] necks={3090251,3090261,3090571,3090540};
        float[] limits={.3f,.3f,.4f,.5f}, factors={.92f,.88f,.94f,.91f};
        for(int i=0;i<necks.Length;i++) {
            var gear=Wear(necks[i]);
            Near(Read(gear,"Incoming",limits[i]-.001f),factors[i],"low HP");
            Near(Read(gear,"Incoming",limits[i]),1,"threshold");
            Near(Read(gear,"Incoming",1f),1,"healthy");
        }
        foreach(int wrist in new[]{3090252,3090262,3090572}) {
            var gear=Wear(wrist);
            float factor=wrist==3090252?1.10f:wrist==3090262?1.15f:1.18f;
            Near(Read(gear,"Build",false,.1f),1,"noncrit");
            Near(Read(gear,"Build",true,.499f),factor,"critical");
            Near(Read(gear,"Build",true,.5f),wrist==3090572?1:factor,"Dusk threshold");
        }
    }
    static void Timing() {
        int[] capes={3090253,3090254,3090263,3090264,3090500};
        float[] gains={.06f,.10f,.09f,.15f,.06f};
        for(int i=0;i<capes.Length;i++){
            var gear=Wear(capes[i]);
            Near(Read(gear,"DodgeStamina",.499f),gains[i],"cloak low");
            Near(Read(gear,"DodgeStamina",.5f),i==1||i==3?0:gains[i],"cloak boundary");
        }
        var roll=typeof(Evasion).GetMethod("GearContact",Private);
        var meter=typeof(Evasion).GetMethod("DevastateContact",Private);
        foreach(int hz in new[]{12,30,60,120}){
            var evasion=new Evasion();
            Func<bool> charge=()=>(bool)meter.Invoke(evasion,null);
            Func<bool> contact=()=>(bool)roll.Invoke(evasion,null);
            float dt=1f/hz;
            Expect(!contact()&&!charge(),"standing");
            evasion.Advance(true,dt);
            for(int i=0;i<hz*.10f;i++)evasion.Advance(true,dt);
            Expect(contact()&&!contact()&&!evasion.Consume(),"ordinary dodge once, no counter");
            Expect(evasion.Contact()&&!contact()&&evasion.Consume()&&!evasion.Contact(),"overlap");
            Expect(charge()&&!charge(),"a simultaneous blade and field pay once");
            evasion.Advance(false,dt);evasion.Advance(true,dt);
            Expect(charge()&&evasion.Contact()&&contact()&&!contact()&&evasion.Consume(),"boss first");
            Expect(!charge(),"consuming the counter must not reset Devastate");
            evasion.Advance(false,dt);evasion.Advance(true,dt);
            for(int i=0;i<hz*.2f;i++)evasion.Advance(true,dt);
            Expect(!contact()&&!evasion.Contact(),"late dodge");
            Expect(charge()&&!charge(),"ordinary evade after the perfect window");
            evasion.Advance(false,dt);
            Expect(!charge(),"end of roll");
            for(int n=0;n<8;n++){
                evasion.Advance(true,dt);
                for(int i=0;i<hz*.39f;i++)evasion.Advance(true,dt);
                Expect(charge()&&!charge(),"extended evade window");
                evasion.Advance(false,dt);
            }
        }
    }
    static void Armour() {
        var stars=Set(3048600,5,3090500);
        Near(Hit(stars,false,false,1.99f),1.16f,"Astronomer and mantle");
        Near(Hit(stars,false,false,2),1.10f,"mantle expired");
        Near(Hit(stars,false,false,3),1,"set expired");
        var faint=Set(3130400,5,0);
        Near(Hit(faint,false,false,10,3.99f),1.12f,"parry");
        Near(Hit(faint,false,false,10,4),1,"parry expired");
        Near(Hit(Set(3130400,4,3130430),false,false,10,0),1,"duplicate slot");
        Near(Hit(Set(3131200,5,0),true,false,10,10,1,false,true),1.12f,"Klaus stun");
        Near(Hit(Set(3048400,5,3090260),true,false,10,10,1,true),1.20f,"cursed Crown");
        Near(Hit(Set(3134960,5,3090570),false,true,10,10,.249f),1.31f,"Deathly and Breaker");
        Near(Hit(Set(3134960,3,0),false,false,10,10,.25f),1,"Deathly threshold");
        var guard=Set(3026400,5,0);
        Near(Read(guard,"GuardStamina",true,0),.08f,"guard");
        Near(Read(guard,"GuardStamina",true,1),0,"partial guard");
        Near(Read(guard,"GuardStamina",false,0),0,"no guard");
        var bride=Set(3026600,5,0);
        object[] healing={1f,0f};
        Near(Read(bride,"DodgeHealing",healing),.03f,"heal");
        healing[0]=8.99f;
        Near(Read(bride,"DodgeHealing",healing),0,"heal cooldown");
        healing[0]=9f;
        Near(Read(bride,"DodgeHealing",healing),.03f,"heal available");
        Expect(!Attire.Parry(false,null)&&Attire.Parry(true,null),"native parry result");
    }
    static void Trials(){
        object all=Wear(3090600,3090601,3090602,3090603);
        Near(Read(all,"TrialStrike",true,.29f,5.99f),.20f,"ring and cloak");
        Near(Read(all,"TrialStrike",true,.3f,5.99f),.08f,"ring threshold");
        Near(Read(all,"TrialStrike",true,.29f,6f),.12f,"cloak expiry");
        Near(Read(all,"TrialStrike",false,.29f,6f),0,"no execute on ordinary enemies");
        Near(Read(all,"TrialBuild",3.99f),1.25f,"nightmare dodge");
        Near(Read(all,"TrialBuild",4f),1f,"nightmare expiry");
        foreach(string name in new[]{"ModifiesStrike","Travel","Harvest","ObserveDodge"}){
            var flag=Outfit.GetProperty(name,Private);
            Expect((bool)flag.GetValue(all,null),name);
            Expect(!(bool)flag.GetValue(Wear(),null),"unequip "+name);
        }
        Near(Read(Wear(3090602),"TrialStrike",true,.1f,0f),0,"bracelet only");
        Near(Read(Wear(3090601),"TrialBuild",1f),1,"necklace only");
    }
    static void Main() {
        Jewellery();Timing();Armour();Trials();
        Console.WriteLine("PASS "+cases+" accessory, armour, Devastate, overlapping contact and expiry checks.");
    }
}
