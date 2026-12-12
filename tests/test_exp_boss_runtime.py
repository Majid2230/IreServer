"""Optional headless combat checks, isolated from the game and live saves.

Set IRE_BOSS_AUDIT_DIR to the directory containing ire-audit/ and
IRE_BOSS_MONO_IMAGE to a local Docker image with mono and mcs.
Set IRE_BOSS_CLIENT_DIR to the directory containing the edition's
Assembly-CSharp.dll to include call-site validation. Set IRE_BOSS_GAME_DIR
to the generated server root to check bundles using UnityPy. These checks
exercise managed code only. Unity playtesting remains separate.
"""
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
AUDIT = os.environ.get("IRE_BOSS_AUDIT_DIR")
IMAGE = os.environ.get("IRE_BOSS_MONO_IMAGE")
CLIENT = os.environ.get("IRE_BOSS_CLIENT_DIR")
GAME = os.environ.get("IRE_BOSS_GAME_DIR")

# Use the supplied libraries for the target profile. Keep the host Mono
# runtime on its own system libraries while running reflection tests.
BUILD = r"""
for f in /refs/*.dll; do dest=$(basename "$f"); case "$dest" in mscorlib.dll|System*.dll|Mono.Security.dll|Assembly-CSharp.dll) continue;; esac; ln -s "$f" "$dest"; done
cp /client/Assembly-CSharp.dll .
mcs -nostdlib -noconfig -target:library -out:IreExpansion.dll -r:/refs/mscorlib.dll -r:/refs/System.dll -r:/refs/System.Core.dll -r:/refs/Assembly-CSharp.dll -r:/refs/Assembly-CSharp-firstpass.dll -r:/refs/UnityEngine.dll -r:/refs/BMNet.dll -r:/refs/BehaviorDesignerRuntime.dll /src/expansion/BossDance.cs
cat > probe.cs
mcs -out:probe.exe $CHECK_DEFINE $DATA_DEFINE probe.cs
mono probe.exe
"""

HARNESS = r"""
using System;
using System.IO;
using System.Reflection;
using System.Runtime.Serialization;
class Mini {
 const BindingFlags all=BindingFlags.Instance|BindingFlags.Static|BindingFlags.NonPublic|BindingFlags.Public;
 static void Main() {
  var app=Assembly.LoadFrom("Assembly-CSharp.dll");
  var extension=Assembly.LoadFrom("IreExpansion.dll");
  var dance=extension.GetType("Ire.BossDance");
  var profile=dance.GetMethod("Profile",all);
  AppDomain.CurrentDomain.AssemblyResolve += delegate(object sender, ResolveEventArgs args) {
   string name = args.Name.Split(',')[0];
   if (name=="mscorlib") return typeof(object).Assembly;
   string fn = "/refs/"+name+".dll";
   if(File.Exists(fn)) return Assembly.LoadFrom(fn);
   return null;
};
  var score=(Array)dance.GetField("scores",all).GetValue(null);
  int count=0;
  for(int n=180000;n<185000;n++){
    int k=(int)profile.Invoke(null,new object[]{n});
    if(k>=0){
      if(k>=score.Length)throw new Exception("Unknown score "+n);
      count++;
    }
  }
  if(count!=63)throw new Exception("Expected 63 actors");
  var actor=app.GetType("Ire.MonsterController");
  var ctl=FormatterServices.GetUninitializedObject(actor);
  var health=app.GetType("Ire.HP");
  var hp=FormatterServices.GetUninitializedObject(health);
  health.GetField("maxHealth",all).SetValue(hp,100f);
  app.GetType("Ire.MoveController").GetField("hp",all).SetValue(ctl,hp);
  var d=FormatterServices.GetUninitializedObject(dance);
  dance.GetField("owner",all).SetValue(d,ctl);
  int nTests=0;
  foreach(var x in score){
    dance.GetField("score",all).SetValue(d,x);
    var tempos=(Array)x.GetType().GetField("beats").GetValue(x);
    foreach (float h in new float[]{90f,68f,50f,34f,12f}){
      health.GetField("health",all).SetValue(hp,h);
      int idx=(int)dance.GetProperty("Phase",all).GetValue(d,null);
      if(idx!=(h>68f?0:h>34f?1:2))throw new Exception("Phase "+h);
      foreach (var command in (Array)tempos.GetValue(idx)){
        int cmd=Convert.ToInt32(command);
        if(cmd!=100&&cmd!=101&&(cmd<300||cmd>305))throw new Exception("Command "+cmd);
      }
      for(int k=0;k<160;k++){
        dance.GetField("elapsed",all).SetValue(d,k*.05f);
        float bend=(float)dance.GetMethod("Bend",all).Invoke(d,null);
        if(float.IsNaN(bend)||Math.Abs(bend)>1.26f)throw new Exception("Invalid bend");
        nTests++;
      }
    }
  }
  Console.WriteLine("{0} active profiles, {1} C# steering samples", count, nTests);

  var mark=dance.GetNestedType("Mark",all);
  var vec=mark.GetField("center",all).FieldType;
  var marks=Array.CreateInstance(mark,4);
  var m=Activator.CreateInstance(mark);
  mark.GetField("radius",all).SetValue(m,4f);
  mark.GetField("hollow",all).SetValue(m,true);
  mark.GetField("visible",all).SetValue(m,1f);
  mark.GetField("seen",all).SetValue(m,7);
  mark.GetField("drawnFrame",all).SetValue(m,100);
  marks.SetValue(m,0);
  dance.GetField("marks",all).SetValue(d,marks);
  dance.GetField("count",all).SetValue(d,1);
  Func<float,float,int,bool> contact=(x,y,f)=>(bool)dance.GetMethod("InMark",all).Invoke(d,new object[]{Activator.CreateInstance(vec,new object[]{x,y,0f}), f});
  if(contact(0,0,100)||!contact(3f,0,100)||contact(4.5f,0,100)||contact(3,2.5f,100)||contact(3,0,105))throw new Exception("Hollow ring edge or timing");
  mark.GetField("visible",all).SetValue(m,.3f);
  mark.GetField("hollow",all).SetValue(m,false);
  marks.SetValue(m,1);
  dance.GetField("count",all).SetValue(d,2);
  if(contact(0,0,100))throw new Exception("Unseen neighbor incorrectly hit inside ring");
  mark.GetField("visible",all).SetValue(m,.9f); marks.SetValue(m,1);
  if(!contact(0,0,100))throw new Exception("Visible disc should be active");
  mark.GetField("seen",all).SetValue(m,2); marks.SetValue(m,1);
  if(contact(0,0,100))throw new Exception("Short frame budget");
  Console.WriteLine("Combat geometry and visibility tests passed");

#if CHECK_HOOKS

  string[] names={"Reset","Attack","MoveTo"}, hooks={"Attach","Sequence","Steer"};
  for(int idx=0;idx<names.Length;idx++){
    bool found=false;
    var bytes=actor.GetMethod(names[idx],all).GetMethodBody().GetILAsByteArray();
    for(int j=0;j<bytes.Length-4;j++){
      if(bytes[j]!=40 || bytes[j+4]!=10)continue;
      MethodBase target=actor.Module.ResolveMethod(BitConverter.ToInt32(bytes,j+1));
      if(target.Name==hooks[idx] && target.DeclaringType==dance){found=true;break;}
    }
    if(!found)throw new Exception("Missing hook " + hooks[idx]);
  }
  Console.WriteLine("All three compiled extension call sites resolved");
#endif
#if CHECK_DATA

  string[] streams = { /*UNITY_ROWS*/ };
  object[] catalogs = new object[3];
  string[] caches = {"Monster", "MonsterAction", "MonsterAffect"};
  string[] entities = {"Monster", "Action", "Affect"};
  for(int block=0; block<caches.Length; block++) {
    var catalog=app.GetType("Ire.SData"+caches[block]+"Mgr",true);
    var item=app.GetType("Ire.SData"+entities[block],true);
    object instance=catalogs[block]=Activator.CreateInstance(catalog);
    string[] csv=streams[block].Split('\n');
    string[] columns=csv[0].Split('\t');
    var items=Array.CreateInstance(item, csv.Length - 1);
    for(int k=1; k<csv.Length; k++){
      var fields=csv[k].Split('\t');
      var row=Activator.CreateInstance(item);
      for(int j=0;j<(block==0 ? 2:columns.Length);j++){
        var f=item.GetField(columns[j],all);
        if(f==null)throw new Exception("Unknown field "+columns[j]);
        Type kind=f.FieldType;
        if(kind==typeof(bool)) f.SetValue(row,fields[j]=="1");
        else if(kind.IsEnum) f.SetValue(row,Enum.ToObject(kind,Int32.Parse(fields[j])));
        else f.SetValue(row, Convert.ChangeType(fields[j],kind,System.Globalization.CultureInfo.InvariantCulture));
      }
      items.SetValue(row,k-1);
    }
    if(!(bool)catalog.GetMethod("Initialize",all).Invoke(instance,new object[]{items}))throw new Exception("Duplicate "+caches[block]);
    Console.WriteLine("{0} original reader loaded {1} records", caches[block],items.Length);
  }
  int bindings=0;
  for(int lid=181000;lid<=182002;lid++){
    if((int)profile.Invoke(null,new object[]{lid})<0)continue;
    object mon=catalogs[0].GetType().GetMethod("Find",all).Invoke(catalogs[0],new object[]{lid});
    string akey=(string)mon.GetType().GetField("Name",all).GetValue(mon);
    var actions=(System.Collections.IList)catalogs[1].GetType().GetMethod("Find",all).Invoke(catalogs[1],new object[]{akey});
    if(actions==null || actions.Count==0 || !akey.StartsWith("Tide"))throw new Exception("Missing moveset " + lid);
    foreach(var action in actions){
      string fx=(string)action.GetType().GetField("AffectName",all).GetValue(action);
      if(fx.Length==0)continue;
      var effect=catalogs[2].GetType().GetMethod("Find",all).Invoke(catalogs[2],new object[]{fx});
      if(effect==null)throw new Exception("Missing status " + fx);
      bindings++;
    }
  }
  Console.WriteLine("All 63 actors loaded with {0} affect bindings", bindings);

#endif
  GC.SuppressFinalize(d); GC.SuppressFinalize(hp); GC.SuppressFinalize(ctl);

 }
}
"""


def _unity_inputs(folder):
    """Give the edition's three managed readers the actual built catalogs."""
    import json
    import UnityPy
    path = Path(folder)
    version = str(json.loads((path / "checks.json").read_text())["revision"])
    directory = path / "patch" / "Android" / "251" / version
    records = {}
    for name, keys in (("defaultdata", ("Monster",)), ("gamedata", ("MonsterAction", "MonsterAffect"))):
        env = UnityPy.load(str(directory / (name + ".10birds")))
        entries = {o.peek_name(): o for o in env.objects if o.type.name == 'MonoBehaviour'}
        for key in keys:
            records[key] = entries['SystemData_' + key].read_typetree()['data']
    streams = []
    for key, rows in records.items():
        columns = ('Index', 'Name') if key == 'Monster' else tuple(rows[0])
        lines = ['\t'.join(columns)]
        for row in rows:
            fields = [str(row[k]) for k in columns]
            if any('\t' in f or '\n' in f for f in fields):
                raise ValueError("Unsupported control character in combat record")
            lines.append('\t'.join(fields))
        streams.append('@"' + '\n'.join(lines).replace('"', '""') + '"')
    return ','.join(streams)


@unittest.skipUnless(AUDIT and IMAGE, "Opt in with IRE_BOSS_AUDIT_DIR and IRE_BOSS_MONO_IMAGE")
class ManagedCombat(unittest.TestCase):
    def test_compiled_combat(self):
        refs = Path(AUDIT).resolve() / "ire-audit"
        client = Path(CLIENT).resolve() if CLIENT else refs
        self.assertTrue((client / "Assembly-CSharp.dll").is_file())
        cmd = ["docker", "run", "--pull=never", "--rm", "-i", "--network", "none",
               "-v", f"{refs}:/refs:ro", "-v", f"{ROOT}:/src:ro",
               "-v", f"{client}:/client:ro",
               "-e", "CHECK_DEFINE=" + ("-define:CHECK_HOOKS" if CLIENT else ""),
               "-e", "DATA_DEFINE=" + ("-define:CHECK_DATA" if GAME else ""),
               IMAGE, "sh", "-ec", BUILD]
        body = HARNESS.replace("/*UNITY_ROWS*/", _unity_inputs(GAME)) if GAME else HARNESS
        result = subprocess.run(cmd, input=body, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("63 active profiles, 14400 C# steering samples", result.stdout)
        self.assertIn("Combat geometry and visibility tests passed", result.stdout)
        if GAME:
            self.assertIn("All 63 actors loaded", result.stdout)
        if CLIENT:
            self.assertIn("All three compiled extension call sites resolved", result.stdout)


if __name__ == "__main__":
    unittest.main()
