using UnityEngine;

namespace Ire
{
    public static class Pilgrim
    {
        const int PilgrimCard=175412, PilgrimActor=183532;
        const float Pace=1.30f;
        // Register the whole formation before the native victory group
        // caches its children. The King's shadow has its own spawner.
        public static void Formation(Mother room)
        {
            if(GameMgr.game_data==null || room.InAttackDistance==null || !room.is_key)return;
            int card=GameMgr.game_data.Index;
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
        static bool Active(MonsterController actor){
            return actor!=null && actor.MonsterIndex==PilgrimActor &&
                   GameMgr.game_data!=null && GameMgr.game_data.Index==PilgrimCard;
        }
        public static float Travel(MonsterController actor,float value){
            return Active(actor)?value*Pace:value;
        }
        public static Vector3 Motion(MoveController mover,Vector3 velocity){
            if(Active(mover as MonsterController)){
                velocity.x*=Pace;
                velocity.z*=Pace;
            }
            return velocity;
        }
        // Morgan's animation events already drive the native weapon
        // collider, particles and AI transitions. Advance that one clock.
        // Keep freezes, critical executions and stagger recovery intact.
        public static void Tick(MonsterController actor)
        {
            if(actor!=null && actor.MonsterIndex>=183505 && actor.MonsterIndex<=183507 &&
               GameMgr.game_data!=null && GameMgr.game_data.Index==175305){
                if(actor.GetComponent<DrownedPack>()==null)actor.gameObject.AddComponent<DrownedPack>();
                return;
            }
            if(!Active(actor)||actor.CharacterAnimation==null)return;
            var anim=actor.CharacterAnimation.GetComponent<Animator>();
            if(anim==null||anim.speed<=0f)return;
            if(anim.speed!=1f && anim.speed!=Pace)return;
            bool free=actor.HP!=null && actor.HP.IsAlive &&
                !actor.IsPartAttacking && !actor.IsBackAttacking &&
                actor.Status!=null && !actor.Status.IsGroggy &&
                !actor.Status.IsAbnormalActivate(AbnormalType.Stun);
            float rate=free?Pace:1f;
            if(anim.speed!=rate)anim.speed=rate;
        }
    }

    // The three solo trees can wait indefinitely while another body
    // blocks the approach. Yield to the original tree whenever it is
    // moving or playing an action. Ask the controller for a native combo
    // only after it stalls in neutral, never during a hit or transition.
    public sealed class DrownedPack : MonoBehaviour
    {
        static readonly int idle=Animator.StringToHash("Base Layer.Idle");
        static readonly int run=Animator.StringToHash("Base Layer.Run");
        static readonly Command[][] moves={
            new[]{Command.Attack1,Command.Attack1,Command.Attack1},
            new[]{Command.Attack2,Command.Attack2,Command.Attack2},
            new[]{Command.Skill2}, new[]{Command.Skill3}, new[]{Command.Skill4},
            new[]{Command.Skill5}, new[]{Command.Skill6}
        };
        static readonly int[,] close={{0,2,1,4,3,6},{1,0,4,2,5,0},{0,3,1,5,4,2}};
        MonsterController actor;
        Animator anim;
        Vector3 previous;
        float still;
        int turn;
        void OnEnable(){
            actor=GetComponent<MonsterController>();
            previous=transform.position;
            turn=0; still=0; anim=null;
        }
        void LateUpdate(){
            if(actor==null||actor.MonsterIndex<183505||actor.MonsterIndex>183507||
               GameMgr.game_data==null||GameMgr.game_data.Index!=175305){enabled=false;return;}
            var game=Util.GetGameManager();
            var target=actor.TargetController;
            if(game==null||game.IsSuspend||actor.HP==null||!actor.HP.IsAlive||
               actor.DetectDistance<=0f||actor.IsFalling||actor.IsPartAttacking||actor.IsBackAttacking||
               actor.Status==null||actor.Status.IsGroggy||actor.Status.IsAbnormalActivate(AbnormalType.Stun)||
               actor.Status.IsAbnormalActivate(AbnormalType.Explosion)||actor.CharacterAnimation==null||
               actor.CharacterAnimation.IsPause()||target==null||!target.IsTargetable()){
                still=0; return;
            }
            if(anim==null)anim=actor.CharacterAnimation.GetComponent<Animator>();
            if(anim==null||anim.speed<=0f||anim.IsInTransition(0)){still=0;return;}
            int state=anim.GetCurrentAnimatorStateInfo(0).fullPathHash;
            var at=transform.position;
            if((state!=idle&&state!=run)||(at-previous).sqrMagnitude>.16f){
                previous=at;still=0;return;
            }
            int slot=actor.MonsterIndex-183505;
            still+=Time.deltaTime;
            if(still<1.9f+slot*.85f)return;
            still=0;
            var goal=target.transform.position;
            float range=(goal-at).magnitude;
            if(range>(slot==0?10f:14f)){
                if(actor.naviAgent!=null)actor.MoveTo(goal,Vector2.up,4f);
                return;
            }
            int choice=close[slot,turn%6];
            if(range>4.5f)choice=slot==0?5:slot==1?(turn%2==0?3:6):1;
            turn++;
            if(actor.naviAgent!=null && actor.naviAgent.enabled && actor.naviAgent.isOnNavMesh)
                actor.Stop();
            actor.LookTarget();
            actor.Attack(moves[choice]);
        }
    }
}
