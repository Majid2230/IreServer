using UnityEngine;

namespace Ire
{
    // One observer per local game, shared by the wardens and the native
    // rematches. No saved camera fields or global time scale are changed.
    public sealed class CombatView : MonoBehaviour
    {
        static CombatView active;
        GameMgr game;
        PlayerController hero;
        readonly Evasion evade=new Evasion();
        int sampled=-1;
        internal bool rematch;
        readonly Framing framing=new Framing();
        LineRenderer ring;
        Material shine;
        internal int Rolls {get{Sample();return evade.Rolls;}}

        // Enter is the only creator. Ordinary campaign hits need no component search.
        internal static CombatView ForGame(GameMgr gm){
            var v=active;
            return v!=null&&v.game==gm?v:null;
        }
        internal static CombatView Enter(GameMgr gm){
            if(gm==null||gm is NetMatchMgr||gm is PrologueMgr)return null;
            var v=ForGame(gm);
            if(v!=null)return v;
            v=gm.GetComponent<CombatView>();
            if(v==null)v=gm.gameObject.AddComponent<CombatView>();
            v.game=gm;active=v;
            return v;
        }
        internal void Wide(float amount){framing.Wide(amount);}
        public static Vector3 Frame(Vector3 offset,CameraMan view){
            var v=active;
            if(v==null||!v.isActiveAndEnabled)return offset;
            var gm=v.game;
            if(gm==null||gm.LocalPlayer==null||gm.LocalPlayer.CameraMan!=view)return offset;
            return offset*v.framing.Step(gm.IsSuspend?0:Time.deltaTime,
                                         gm.LocalPlayer.HP!=null&&gm.LocalPlayer.HP.IsAlive);
        }
        void Sample(){
            if(game==null||game.IsSuspend||game.LocalPlayer==null)return;
            hero=game.LocalPlayer;
            bool roll=hero.CharacterAnimation!=null&&hero.CharacterAnimation.IsEvading();
            evade.Advance(roll,sampled==Time.frameCount?0:Time.deltaTime);
            sampled=Time.frameCount;
        }
        // The quest manager outlives every member of a pack, including
        // the leader. Follow only active rematch actors still in combat.
        void FramePack(){
            if(game.Enemies==null)return;
            int live=0;
            foreach(var m in game.Enemies){
                if(m!=null&&Return(m.MonsterIndex)&&m.isActiveAndEnabled&&
                   m.HP!=null&&m.HP.IsAlive&&m.DetectDistance>0)live++;
            }
            if(live>=2)Wide(live>=3?.28f:.22f);
        }
        void Update(){
            // Player death also suspends the game. Clear the unspent
            // counter before a revive, but preserve it through a pause.
            if(game==null||game.LocalPlayer==null||game.LocalPlayer.HP==null||
               !game.LocalPlayer.HP.IsAlive){
                evade.Consume();
                evade.Advance(false,0);
                if(ring!=null)ring.enabled=false;
                return;
            }
            if(game.IsSuspend)return;
            Sample();
            if(rematch)FramePack();
            if(ring==null||evade.Remaining<=0){
                if(ring!=null)ring.enabled=false;
                return;
            }
            ring.enabled=true;
            ring.transform.position=hero.CachedTransform.position+Vector3.up*.18f;
            ring.transform.rotation=Quaternion.Euler(0,Time.time*137,0);
            for(int j=0;j<=30;j++){
                float a=j*.20944f*evade.Remaining/1.65f;
                ring.SetPosition(j,new Vector3(Mathf.Cos(a),0,Mathf.Sin(a))*.71f);
            }
        }
        internal static LineRenderer Ribbon(Transform root,Material mat,int count,float width,Color hue){
            var go=new GameObject("Combat light");
            go.layer=root.gameObject.layer;go.transform.SetParent(root,false);
            var line=go.AddComponent<LineRenderer>();
            line.sharedMaterial=mat;line.SetVertexCount(count);line.SetWidth(width,width);
            line.SetColors(hue,hue);line.receiveShadows=false;
            line.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            line.useWorldSpace=false;
            return line;
        }
        internal static Material Glow(){
            Shader s=Shader.Find("Sprites/Default");
            if(s==null||!s.isSupported)s=Shader.Find("Particles/Additive");
            return s==null||!s.isSupported?null:new Material(s);
        }
        // Scripted hits resolve geometry and parry before reaching here.
        // They skip the damage pipeline on invulnerability, so forward just
        // the evasion to Status. This uses the original gauge amount, clamp,
        // feedback and combo unlock without applying HP, hit or status effects.
        sealed class EvadedContact : Affect_Damage {
            internal EvadedContact(){
                isEvaded=true;
                affectData=new SDataAffect{Type=AffectType.Damage,NumDot=1};
            }
        }
        readonly EvadedContact evadedContact=new EvadedContact();

        internal static void ScriptedDodge(GameMgr gm,MoveController target,bool counter){
            if(gm==null||gm.IsSuspend||target==null||gm.LocalPlayer!=target||
               target.HP==null||!target.HP.IsAlive||!target.HP.IsInvincible||
               target.Status==null||target.Status.IsGroggy||target.IsNetPlayer()||
               target.CharacterAnimation==null||!target.CharacterAnimation.IsEvading())return;
            var view=Enter(gm);
            if(view==null)return;
            view.Dodge(target,counter);
            if(view.evade.DevastateContact()){
                // The second argument suppresses groggy and abnormal processing.
                // Status still performs its native evasion check and HUD update.
                target.Status.OnDamage(view.evadedContact,true);
            }
        }
        internal void Dodge(MoveController target,bool counter=true){
            if(game==null||game.IsSuspend||game.LocalPlayer!=target)return;
            Sample();
            if(evade.GearContact())Attire.Dodge(hero);
            if(!counter||!evade.Contact())return;
            if(ring==null){
                shine=Glow();
                if(shine!=null)ring=Ribbon(transform,shine,31,.083f,new Color(.25f,1,.89f,1));
            }
        }
        internal static bool Return(int id){return id>=183505&&id<=183548||id>=183590&&id<=183593;}
        public static Affect_Damage Evaded(PlayerController player,Affect_Damage hit){
            if(hit==null||!hit.IsEvaded()||hit.IsDot)return hit;
            var enemy=hit.Creator as MonsterController;
            if(enemy==null)return hit;
            bool counter=Return(enemy.MonsterIndex);
            if(!counter&&!Attire.Observe(player))return hit;
            var v=Enter(Attire.CurrentGame);
            if(v!=null)v.Dodge(player,counter);
            return hit;
        }
        internal void Riposte(Affect_Damage hit){
            if(game==null||game.IsSuspend||hit.Creator!=game.LocalPlayer||hit.IsDot||
               hit.IsEvaded()||hit.IsGuarded()||!(hit.GetPhysicalDamage()>0))return;
            Sample();
            if(evade.Consume())hit.DecreaseDamage(13000);
        }
        void OnDestroy(){if(active==this)active=null;if(shine!=null)Destroy(shine);}
    }
}
