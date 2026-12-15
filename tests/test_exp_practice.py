"""Check the single-character HP option with a stub for Unity's hit effects."""
import os
from pathlib import Path
import subprocess
import unittest

IMAGE = os.environ.get("IRE_BOSS_MONO_IMAGE")
SRC = Path(__file__).resolve().parents[1] / "expansion"
STUBS = r"""
using System;
namespace Ire {
 public class MonoBehaviour {}
 public class GUIStyle {}
 public class GameMgr { public PlayerController LocalPlayer; }
 public class PrologueMgr: GameMgr {}
 public class NetMatchMgr: GameMgr {}
 public static class Util {public static GameMgr current;public static GameMgr GetGameManager(){return current;}}
 public class PlayerController {public HP HP = new HP();public void OnDie(Affect_Damage hit){HP.health=0;}}
 public class WebController {public static WebController Instance=new WebController(); public long character_sn=10000;}
 public class PlayerPrefs {public static string GetString(string key,string fallback){return fallback;}}
 public class Debug {public static void Log(string text){}}
 public class Affect_Damage { public float GetPhysicalDamage(){return 2500f;} }
 public class HP {
   public float health=75, maxHealth=100;
   public int contacts;
   public bool IsAlive { get {return health>0;} }
   public void OnDamage(Affect_Damage hit, bool suspended){
     if(!IsAlive)return;
     ++contacts;
     if(!suspended)health=Math.Max(0,health-hit.GetPhysicalDamage());
   }
   public void AddHP(float value){health=Math.Min(maxHealth,health+value);}
 }
}
"""
CASES = r"""
        static void Check(GameMgr gm, long id, bool local, bool suspended, int pref, int initial, int expected){
            state=pref;
            WebController.Instance.character_sn=id;
            if(gm!=null)gm.LocalPlayer=new PlayerController();
            HP hp=local && gm!=null ? gm.LocalPlayer.HP : new HP();
            hp.health=initial;
            for(int i=0;i<25;i++)Hit(hp,new Affect_Damage(),suspended,gm);
            if(hp.health!=expected || (expected>0 && hp.contacts!=25))
                throw new Exception("Unexpected HP or missed impacts "+hp.health);
        }
        public static void Main(){
            var p=new PlayerController();
            Util.current=new GameMgr{LocalPlayer=p};
            state=1;
            Release(p,new Affect_Damage());
            if(p.HP.health!=100)throw new Exception("Local finisher killed player");
            var guest=new PlayerController();
            Release(guest,new Affect_Damage());
            if(guest.HP.IsAlive)throw new Exception("Guest gained protection");
            state=0;
            Release(p,new Affect_Damage());
            if(p.HP.IsAlive)throw new Exception("Disabled practice blocked a death");
            Check(new GameMgr(),10000,true,false,-1,100,100);
            Check(new GameMgr(),10000,true,false,1,75,100);
            Check(new GameMgr(),10000,true,false,0,75,0);
            Check(new GameMgr(),10000,true,false,1,0,0);
            Check(new GameMgr(),10001,true,false,1,75,0);
            Check(new GameMgr(),10000,false,false,1,75,0);
            Check(new PrologueMgr(),10000,true,false,1,75,0);
            Check(new NetMatchMgr(),10000,true,false,1,75,0);
            Check(null,10000,true,false,1,75,0);
            Check(new GameMgr(),10000,true,true,1,75,75);
        }
    }
}
"""

@unittest.skipUnless(IMAGE, "Requires a local Mono image")
class Practice(unittest.TestCase):
    def test_protects_only_live_solo_character(self):
        source = (SRC/"PracticeHP.cs").read_text()
        guard = source[source.index("namespace Ire"):source.index("        public static void Open")]
        result = subprocess.run(["docker","run","--pull=never","-i","--rm",
            "--network","none","--read-only","--cap-drop","ALL",
            "--security-opt","no-new-privileges","--tmpfs","/tmp:rw,size=32m",
            IMAGE,"sh","-ec","cd /tmp; cat > Guard.cs; mcs Guard.cs; mono Guard.exe"],
            input=STUBS+guard+CASES,text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
