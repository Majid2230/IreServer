using System;
using System.Reflection;
using System.Runtime.Serialization;
using Ire;

class TestDevastate {
    class Avatar : PlayerController {
        public float shown;
        public int flashes;
        public override void SetSuperComboGauge(float amount,bool add){
            shown=amount;
            if(add)flashes++;
        }
    }
    class Animation : DualPlayerAnimation {
        public bool rolling;
        public override bool IsEvading(){return rolling;}
        public override bool IsKnockdown(){return false;}
    }
    const BindingFlags Instance=BindingFlags.NonPublic|BindingFlags.Public|BindingFlags.Instance;
    static T Blank<T>(){return (T)FormatterServices.GetUninitializedObject(typeof(T));}
    static void Set<T>(T t,string field,object value){typeof(T).GetField(field,Instance).SetValue(t,value);}
    static void Expect(bool pass,string why){if(!pass)throw new Exception(why);}
    static void Main(){
        var s=Blank<Status>();
        var player=Blank<Avatar>();
        var anim=Blank<Animation>();
        var hp=Blank<HP>();
        hp.health=321f;
        Set<MoveController>(player,"hp",hp);
        Set<MoveController>(player,"status",s);
        Set<MoveController>(player,"characterAnimation",anim);
        Set(s,"owner",player);
        Set(s,"maxSuperCombo",100f);
        var type=typeof(CombatView).GetNestedType("EvadedContact",BindingFlags.NonPublic);
        var dodge=(Affect_Damage)Activator.CreateInstance(type,true);
        Expect(dodge.IsEvaded()&&!dodge.IsGuarded()&&!dodge.IsDot && dodge.GetPhysicalDamage()==0,"evaded-only contact");
        // Unity treats objects with an empty native handle as destroyed.
        // Only managed fields and overridden animation/HUD calls run here.
        Set<UnityEngine.Object>(player,"m_CachedPtr",new IntPtr(1));
        Set<UnityEngine.Object>(anim,"m_CachedPtr",new IntPtr(2));
        anim.rolling=false;
        s.OnDamage(dodge,true);
        Expect(player.flashes==0,"generic invincibility");
        anim.rolling=true;
        for(int i=1;i<=6;i++){
            s.OnDamage(dodge,true);
            float expected=Math.Min(5,i)*.2f;
            Expect(Math.Abs(s.NormalizeSuperCombo-expected)<.00001f && player.shown==s.NormalizeSuperCombo,"Devastate increment");
            Expect(player.flashes==Math.Min(5,i),"native flash and cap");
            Expect(hp.health==321f,"HP");
        }
        Console.WriteLine("PASS native Devastate gauge, 20 points per evade, cap, HUD feedback and HP.");
    }
}
