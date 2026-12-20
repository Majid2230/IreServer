using UnityEngine;
using BMNet;
namespace Ire {
    public static class LastCampaign {
        // Only bind to a live edition-67 roster, never an older paid attempt,
        // a Challenge borrowing its scene, or a different chapter's objective.
        public static void Form(Mother room) {
            var q=GameMgr.game_data;
            var res=GameMgr.response as Res_CreateQuest;
            if(q==null||q.QuestLevel!=6||q.Index<20001||q.Index>20062||
               q.Index==20050||res==null||res.monster_data==null||Gauntlet.Fighting())return;
            int start=184000+(q.Index-20000)*10;
            for(int i=0;i<room.InAttackDistance.Length;i++) {
                var entry=room.InAttackDistance[i];
                var spawn=entry.component as MonsterSpawner;
                if(spawn==null)continue;
                foreach(var mob in res.monster_data) {
                    if(mob.uid!=spawn.UID || mob.index<start+2 || mob.index>start+4)continue;
                    // Unrelated maps have different runway lengths. Start on
                    // the authored pad instead of playing an off-map charge.
                    if(entry.method=="OnEncounter"){
                        entry.method="OnAttack";
                        room.InAttackDistance[i]=entry;
                    }
                    if(mob.index==184582 && mob.uid=="bf21e7e3-bda5-442f-93e6-e309d2814575")
                        Join(room,spawn,184583,false);
                    if(mob.index==184602 && mob.uid=="20d8c64b-2f1f-44ba-8031-e46ea84890a7")
                        Join(room,spawn,184603,true);
                    break;
                }
            }
        }
        static void Join(Mother room,MonsterSpawner lead,int id,bool secondPhase){
            var group=(secondPhase?room.OnDieFriend:room.InAttackDistance)??new ComponentBinding[0];
            string uid=secondPhase?"ca3e9674-33d7-464e-aae2-ee8ac33725e4":"9bc889d4-34a2-4c0c-9b62-b1ba81675226";
            foreach(var binding in group){
                var old=binding.component as MonsterSpawner;
                if(old!=null && old.UID==uid)return;
            }
            Transform pad=lead.transform;
            var node=new GameObject(secondPhase?"Dismounted":"Pale");
            node.transform.parent=pad.parent;
            node.transform.position=pad.position;
            node.transform.rotation=pad.rotation;
            if(!secondPhase){
                NavMeshHit hit;
                for(int side=1;side>=-1;side-=2) {
                    if(NavMesh.SamplePosition(pad.position+side*pad.right*3.3f,out hit,1.3f,-1)){
                        node.transform.position=hit.position;break;
                    }
                }
            }
            var sp=node.AddComponent<MonsterSpawner>();
            sp.UID=uid;
            // This locally registered companion has no separate server loot.
            // InitQuest calls Init even for spawners without a network record.
            sp.ImportMapInfo<SpawnMonsterData>(new SpawnMonsterData{uid=uid,index=id});
            var next=new ComponentBinding[group.Length+1];
            group.CopyTo(next,0);
            next[group.Length]=new ComponentBinding{component=sp,method="OnAttack"};
            if(secondPhase)room.OnDieFriend=next;
            else room.InAttackDistance=next;
        }
    }
}
