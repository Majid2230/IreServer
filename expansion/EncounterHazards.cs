using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        readonly Hazard hazard=new Hazard();
        Mesh hazardMesh;
        MeshRenderer hazardDraw;
        float repulse;
        Vector3 sunCenter;
        bool sunrise;
        void StopHazard(){
            hazard.kind=0;
            if(hazardDraw!=null)hazardDraw.enabled=false;
        }
        void CastHazard(){
            if(prelude||trial.active||hazard.Active||fracture.lost!=0||
               plan.beat+1!=plan.beats||!fill)return;
            if(design==1)hazard.Start(1,plan.origin,Z);
            if(design==8)hazard.Start(8,plan.prey,plan.side);
        }
        void HazardStep(float dt,bool alive,bool pinned){
            if(prelude||!fill||design!=1&&design!=8&&design!=14)return;
            if(gm==null||gm.IsSuspend)return;
            var player=gm.LocalPlayer;
            if(!alive||pinned||broken.Active||groggyWeight>0||transition>0||
               player==null||player.HP==null||!player.HP.IsAlive||actor.DetectDistance<=0||
               openTime>0||trial.active||fracture.lost!=0||actor.IsFalling||
               actor.Status!=null&&actor.Status.IsAbnormalActivate(AbnormalType.Explosion)){
                StopHazard();return;
            }
            if(design==14&&venueChecked&&!hazard.Active){
                if(!sunrise){
                    sunCenter=pavingDraw!=null?pavingDraw.transform.position:
                        Util.GetGroundContact((actor.CachedTransform.position+player.CachedTransform.position)*.5f);
                    sunrise=true;
                }
                hazard.Start(14,sunCenter,Z,solarAge);
            }
            if(!hazard.Active)return;
            if(hazardDraw==null)BuildHazard();
            if(hazardDraw==null)return;
            Vector3 feet=player.CachedTransform.position;
            int old=hazard.beat;
            bool visible=Camera.main!=null&&hazardDraw.enabled&&hazardDraw.isVisible;
            int rate=hazard.Advance(dt,visible,feet);
            if(design==14)solarAge=hazard.SunAge;
            if(hazard.beat!=old)Cue(1,.68f,.72f+old*.23f);
            if(rate>0&&repulse<=0){
                FloorHit(actor,player,feet-hazard.zone.center,rate,lens);
                repulse=.62f;
            }
            repulse=Mathf.Max(0,repulse-dt);
            if(!hazard.Active){StopHazard();return;}
            if(lens!=null&&design!=14)lens.Wide(.19f);
            PaintHazard();
        }
        float solarAge;

        internal static void FloorHit(MonsterController source,PlayerController hero,
                                      Vector3 direction,int rate,CombatView view){
            if(source==null||source.HP==null||!source.HP.IsAlive||rate<=0||
               hero==null||hero.Status==null||hero.Status.IsGroggy||hero.IsNetPlayer()||
               hero.CharacterAnimation==null||hero.CharacterAnimation.IsUntouchable()||
               hero.IsBackAttacking||hero.IsPartAttacking||hero.IsFalling||
               !hero.IsTargetable()||hero.HP==null||!hero.HP.IsAlive)return;
            if(hero.HP.IsInvincible){if(view!=null)view.Dodge(hero);return;}
            var data=new SDataAffect{
                Name="RiftWave",Type=AffectType.Damage,NumDot=1,AttackRate=rate,ElementRate=rate,
                Defensible=true,GuardAttackLevel=1,EffectName=string.Empty,EffectDummyName=string.Empty
            };
            var damage=new Affect_Damage();
            damage.Init(source,hero,ActionType.Floor,data,direction,false);
            hero.AddAffect(damage);
        }

        Vector3[] bands;
        Color32[] bandColors;
        Material fire;
        void BuildHazard(){
            int n=design==8?42:64;
            bands=new Vector3[(n+1)*6];
            bandColors=new Color32[bands.Length];
            var tri=new int[n*30];
            for(int i=0,k=0;i<n;i++)for(int j=0;j<5;j++){
                int a=i*6+j;
                tri[k++]=a;tri[k++]=a+7;tri[k++]=a+6;
                tri[k++]=a;tri[k++]=a+1;tri[k++]=a+7;
            }
            hazardMesh=new Mesh();meshes.Add(hazardMesh);
            hazardMesh.vertices=bands;hazardMesh.triangles=tri;
            var go=new GameObject("Rift boundary");parts.Add(go);
            go.transform.SetParent(actor.transform,false);
            go.layer=actor.gameObject.layer;
            go.AddComponent<MeshFilter>().sharedMesh=hazardMesh;
            hazardDraw=go.AddComponent<MeshRenderer>();hazardDraw.enabled=false;
            fire=new Material(warningMat);
            if(particle)fire.SetColor("_TintColor",Color.white);else fire.color=Color.white;
            hazardDraw.sharedMaterial=fire;hazardDraw.receiveShadows=false;
            hazardDraw.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
        }
        void PaintHazard(){
            var z=hazard.zone;
            var t=hazardDraw.transform;
            t.position=z.center+Y*.098f;t.rotation=Quaternion.identity;
            int n=bands.Length/6-1;
            float heat=Mathf.Clamp01(hazard.time/hazard.Warmup);
            float edge=.073f/(z.Lane?z.width*2:z.radius-z.inner);
            for(int i=0;i<=n;i++){
                float u=i/(float)n;
                Vector3 a=(z.Lane?z.Point(0,u):z.Point(u,0))-z.center;
                Vector3 b=(z.Lane?z.Point(1,u):z.Point(u,1))-z.center;
                float glow=.54f+.46f*Mathf.Sin(age*11+u*Tau*9);
                float pulse=design==1?Mathf.Lerp(.12f,.88f,heat):design==14?.042f:.5f;
                int k=i*6;
                bands[k]=a;bands[k+1]=Vector3.Lerp(a,b,edge);
                bands[k+2]=Vector3.Lerp(a,b,pulse-edge*.53f)+Y*heat*glow*.16f;
                bands[k+3]=Vector3.Lerp(a,b,pulse+edge*.53f)+Y*heat*glow*.16f;
                bands[k+4]=Vector3.Lerp(a,b,1-edge);bands[k+5]=b;
                bandColors[k]=bandColors[k+5]=new Color32(255,(byte)(74+heat*87),22,237);
                bandColors[k+1]=bandColors[k+4]=new Color32(255,33,3,(byte)(19+heat*31));
                bandColors[k+2]=bandColors[k+3]=new Color32(255,(byte)(98+113*glow),53,(byte)(65+heat*105));
            }
            hazardMesh.vertices=bands;hazardMesh.colors32=bandColors;
            hazardMesh.RecalculateBounds();hazardDraw.enabled=true;
        }
        void CloseHazard(){
            StopHazard();
            hazardDraw=null;hazardMesh=null;
            if(fire!=null)Destroy(fire);
            fire=null;sunrise=false;solarAge=repulse=0;
        }
    }
}
