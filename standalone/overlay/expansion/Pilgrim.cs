using UnityEngine;

namespace Ire
{
    public static class Pilgrim
    {
        // Register the whole formation before the native victory group
        // caches its children. The King's shadow has its own spawner.
        public static void Formation(Mother room)
        {
            if(GameMgr.game_data==null || room.InAttackDistance==null || !room.is_key)return;
            int card=GameMgr.game_data.Index;
            LastCampaign.Form(room);
            var guards=EditionMap.ExtraSpawns(card);
            if(guards==null)return;
            var bindings=room.InAttackDistance;
            BossSpawner lead=null;
            foreach(var link in bindings){
                var spawn=link.component as BossSpawner;
                if(spawn==null)continue;
                if(System.Array.IndexOf(guards,spawn.UID)>=0)return;
                if(card==175405 && spawn.UID!="b5822c90-0bde-41fe-a7fd-3d3d37b1f8f8")continue;
                lead=spawn;
            }
            if(lead==null)return;
            var extended=new ComponentBinding[bindings.Length+guards.Length];
            bindings.CopyTo(extended,0);
            for(int i=0;i<guards.Length;i++){
                var node=new GameObject("Rift companion "+i);
                var anchor=lead.transform;
                node.transform.parent=anchor.parent;
                // Rifthound leaps 22 units into the arena. The soldier
                // opens in place and the Faint advances about five units.
                // Offset their starting points so both land by the hound.
                float advance=card==175305?(i==0?18f:13f):1.5f;
                node.transform.position=anchor.position+anchor.right*(i==0?-3.4f:3.4f)+anchor.forward*advance;
                node.transform.rotation=anchor.rotation;
                var spawn=node.AddComponent<BossSpawner>();
                spawn.UID=guards[i];
                // These three native elite bosses start their behavior after the
                // encounter animation. The knights and Dust join in combat.
                extended[bindings.Length+i]=new ComponentBinding{component=spawn,method=card==175305?"OnEncounter":"OnAttack"};
            }
            room.InAttackDistance=extended;
        }
        public static float Travel(MonsterController actor,float value){
            return RematchTiming.Scale(actor)*value;
        }
        // Scale each frame, not just the initial Move event. A tell ending
        // during a lunge cannot leave the next part of it at the wrong pace.
        public static Vector3 Motion(Vector3 velocity, MonsterController actor){
            if(velocity.x==0f&&velocity.z==0f)return velocity;
            float pace=RematchTiming.Scale(actor);
            velocity.x*=pace;
            velocity.z*=pace;
            return velocity;
        }
        public static void Tick(MonsterController actor)
        {
            if(actor==null)return;
            RematchTiming.Step(actor);
        }
    }
}
