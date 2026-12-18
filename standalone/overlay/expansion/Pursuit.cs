using UnityEngine;
namespace Ire
{
    public sealed partial class BossArt
    {
        Footwork stepPose;
        NavMeshPath pursuit;
        NavMeshAgent walker;
        float routeDelay,stepLength,anchored;
        Vector3 watchPoint;
        bool savedEnabled,walking;
        void TakeRoute(){
            walker=actor.naviAgent;
            if(walker!=null){
                savedEnabled=walker.enabled;
            }
            anchored=routeDelay=0;
            walking=false;stepPose=new Footwork();
            stepLength=.95f;
            watchPoint=actor.CachedTransform.position;
        }
        void StopRoute(){
            if(walking && walker!=null && walker.enabled && walker.isOnNavMesh)walker.Stop();
            walking=false;routeDelay=0;stepPose=new Footwork();
        }
        void FreeRoute(){
            StopRoute();
            if(walker!=null){
                // Native NaviStart sets both speed and facing on every command.
                walker.updateRotation=true;
                if(!savedEnabled)walker.enabled=false;
            }
            walker=null;
        }
        float Interval(){
            float period=Footwork.Sample(design,chapter,DeckTurn,queen,0,O,Z).period;
            return prelude?period*.96f:Mathf.Max(.36f,period*(.85f-.020f*difficulty));
        }
        bool PathTo(Vector3 start,Vector3 goal){
            NavMeshHit hit;
            if(!NavMesh.SamplePosition(goal,out hit,1.18f,-1))return false;
            if(Mathf.Abs(hit.position.y-start.y)>1.2f || !Util.IsOnGround(hit.position))return false;
            if(pursuit==null)pursuit=new NavMeshPath();
            if(!NavMesh.CalculatePath(start,hit.position,-1,pursuit)||
               pursuit.status!=NavMeshPathStatus.PathComplete)return false;
            walker.destination=hit.position;
            return true;
        }
        void Pursue(float dt,Vector3 start,Vector3 hero,bool approach=false){
            Vector3 look=hero-start;look.y=0;
            if(look.sqrMagnitude>.001f)
                body.rotation=Quaternion.Slerp(body.rotation,Quaternion.LookRotation(look),Mathf.Min(1,dt*10));
            float u=1-rest/Mathf.Max(.1f,stepLength);
            stepPose=Footwork.Sample(design,chapter,DeckTurn,queen,u,start,hero);
            if(approach){
                stepPose.goal=hero-look.normalized*1.85f;
                stepPose.speed=Mathf.Max(stepPose.speed,4.57f+difficulty*.106f);
            }
            if(walker==null)return;
            routeDelay-=dt;
            if(routeDelay>0)return;
            routeDelay=.215f;
            if(!walker.enabled){
                NavMeshHit hit;
                if(!NavMesh.SamplePosition(start,out hit,.52f,-1))return;
                walker.enabled=true;
            }
            if(!walker.isOnNavMesh)return;
            if(!PathTo(start,stepPose.goal)&&!PathTo(start,hero)){
                StopRoute();routeDelay=.4f;return;
            }
            walker.speed=stepPose.speed;
            walker.updateRotation=false;
            walker.Resume();
            walking=true;
        }
    }
}
