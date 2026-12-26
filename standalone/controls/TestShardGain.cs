using System;
using System.Reflection;
using Ire;

public static class TestShardGain {
  static Type t=typeof(ShardPreview).Assembly.GetType("Ire.ShardGain");
  static BindingFlags priv=BindingFlags.Instance|BindingFlags.NonPublic;
  static ConstructorInfo ctor=t.GetConstructor(priv,null,new Type[]{typeof(int),typeof(int),typeof(int)},null);
  static FieldInfo before=t.GetField("Before",priv),gain=t.GetField("Gain",priv),lost=t.GetField("Lost",priv);
  static MethodInfo message=t.GetMethod("Message",priv);
  static int cases;
  static void Check(bool b){if(!b)throw new Exception("Incorrect shard preview");}
  static object Project(int a,int v,int max){
    object result=ctor.Invoke(new object[]{a,v,max});
    int b=(int)before.GetValue(result),g=(int)gain.GetValue(result),w=(int)lost.GetValue(result);
    Check(b==Math.Min(a,max) && g>=0 && w>=0 && g+w==v && b+g==Math.Min(a+v,max));
    ++cases;return result;
  }
  static void Expect(int type,int a,int v,int max,params string[] fields){
    string s=(string)message.Invoke(Project(a,v,max),new object[]{type,"Test"});
    foreach(string word in fields)Check(s.Contains(word));
    Check(s.Split('\n').Length==3);
  }
  public static void Main(){
    for(int points=0;points<=420;++points)
      foreach(int line in new int[]{1,3,5,7,9,11,12,13,14,15,16,17,20})
        foreach(int unit in new int[]{3,7,20,30,50,60,100})
           foreach(int max in new int[]{300,700,3000,3900,4500,5000,6000,7500,10000,15000})
             Project(points*unit,line*unit,max);
    Expect(4,9660,600,10000,"96.6%","Gain +3.4%","Wasted 2.6%");
    Expect(4,9990,600,10000,"99.9%","Gain +0.1%","Wasted 5.9%");
    Expect(4,10000,600,10000,"At cap","No gain");
    Expect(0,15000,2000,15000,"150%","At cap");
    Expect(7,4380,600,10000,"43.8%","49.8%","Gain +6%");
    Expect(6,7956+2040,400,10000,"99.96%","Gain +0.04%","Wasted 3.96%");
    Expect(6,7956+2000,400,10000,"99.56%","Gain +0.44%","Wasted 3.56%");
    Expect(6,7956+2100,400,10000,"100%","No gain");
    Expect(24,270,60,300,"270 ms","Gain +30 ms","Wasted 30 ms");
    Expect(36,686,140,700,"6.86 m","Gain +0.14 m","Wasted 1.26 m");
    Console.WriteLine("PASS "+cases+" shard calculations including rounded caps, guaranteed critical, dodge and pickup.");
  }
}
