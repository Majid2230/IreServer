using System.Collections.Generic;
using UnityEngine;

namespace Ire
{
    public static class CombatStartup
    {
        // Only our ARM64 host runs the old player in a 64-bit process.
        // Check once during load. Unknown platforms retain all original effects.
        static bool checkedHost,translated;
        internal static void Begin(){
            if(checkedHost)return;
            checkedHost=true;
            if(Application.platform!=RuntimePlatform.Android)return;
            try{
                using(var process=new AndroidJavaClass("android.os.Process"))
                    translated=process.CallStatic<bool>("is64Bit");
            }catch(System.Exception){translated=false;}
        }

        // Retain native health, death animation, decay, rewards and cleanup.
        // This only selects the existing non-fragmenting animation branch.
        public static bool Fragments(bool enabled,MoveController actor){
            return enabled&&(!translated||actor==null||actor.GetType()!=typeof(MonsterController));
        }

        // BreakAll already disabled navigation and stopped the rigidbody.
        // For plain scenery retain the burst, recorder, decay and OnEnd, and
        // retire the original collider and mesh without generating rigid shards.
        public static bool RetireProp(BreakableController prop,Collider collider){
            if(!translated||prop==null||prop.GetType()!=typeof(BreakableController)||prop.unbreakable)
                return false;
            var mesh=prop.GetComponent<Renderer>();
            if(mesh==null||collider==null)return false;
            mesh.enabled=false;
            collider.enabled=false;
            return true;
        }

        // Use the HUD's original queue. First contact can reuse the same
        // inactive gauge as a later hit, with no enemy or combat state attached.
        public static void PrepareGauge(QuestHUD hud, Queue<MonsterGauge> spare)
        {
            if (hud == null || hud.information == null || spare == null || spare.Count != 0 ||
                GameMgr.game_data == null || GameMgr.game_data.QuestType != 0) return;
            var prefab = ResourcesMgr.LoadResource("UI/HUD/MonsterHP") as GameObject;
            if (prefab == null || prefab.GetComponent<MonsterGauge>() == null) return;
            var panel = hud.information.AddPrefab(prefab);
            if (panel == null) return;
            var gauge = panel.GetComponent<MonsterGauge>();
            panel.gameObject.SetActive(false);
            if (gauge != null) spare.Enqueue(gauge);
        }
    }
}
