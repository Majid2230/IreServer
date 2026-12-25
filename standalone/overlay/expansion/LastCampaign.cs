using UnityEngine;
using BMNet;
namespace Ire {
    public static class LastCampaign {
        // The last two branches in the retail Rifthound, Shadow Soldier
        // and Faint trees end at level 80. Above that they chase forever.
        // Resolve only the actor's own level predicate, never the target's
        // level or the actual level used for damage, defence and UI.
        public static int DecisionLevel(MoveController actor) {
            int level=actor.Level;
            if(level<=80)return level;
            var who=actor as MonsterController;
            var q=GameMgr.game_data;
            if(who==null||q==null)return level;
            int slot=who.MonsterIndex;
            // The Drowned Three use the same solo trees at levels 176–178.
            // Limit just BM_Determine's self-level lookup, for these three
            // actors in this room. Keep the full level for every combat roll.
            if(q.Index==175305 && slot>=183505 && slot<=183507 && !Gauntlet.Fighting())
                return 80;
            if(q.QuestLevel!=6||q.Index<20001||q.Index>20062)return level;
            int seat=slot-184000-(q.Index-20000)*10;
            if(seat<2||seat>4)return level;
            switch(RematchScore.Family(slot)){
                case 505: case 506: case 507: case 601:
                    if(!Gauntlet.Fighting())return 80;
                    break;
            }
            return level;
        }

        // A prior run may have already opened Rift V and VI. Keep the
        // server's unlocks separate from the replay's own completion ranks.
        static int gates, generation;
        static bool haveGates, refreshed;
        public static void BeginLogin(){
            generation++; gates=0; haveGates=false; refreshed=false;
        }
        public static bool HasCampaignCache(string key){
            // Refresh the last build's locally cached stars on first camp.
            if(!refreshed){refreshed=true;return false;}
            return SaveDataMgr.ExistUserData(key);
        }
        public static void LoadGates(CampMgr camp){
            if(!haveGates)camp.StartCoroutine(ReadGates(generation));
        }
        static System.Collections.IEnumerator ReadGates(int session){
            string packet="{\"pid\":91542,\"packet\":{\"profile\":\""+LocalServices.Profile()+"\"}}";
            using(var w=new WWW(LocalServices.Region,System.Text.Encoding.UTF8.GetBytes(packet))){
                float end=Time.realtimeSinceStartup+8f;
                while(!w.isDone && Time.realtimeSinceStartup<end)yield return null;
                if(session!=generation||!w.isDone||!string.IsNullOrEmpty(w.error))yield break;
                string[] parts=w.text.Split('|');
                int mask;
                if(parts.Length==5&&parts[0]=="41"&&int.TryParse(parts[4],out mask)&&mask>=0&&mask<=3){
                    gates=mask; haveGates=true;
                }
            }
        }
        public static bool RiftGate(int index,int level){
            return Util.IsClearedQuest(index,level) ||
                (level==6&&((index==20035&&(gates&1)!=0)||(index==20063&&(gates&2)!=0)));
        }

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
