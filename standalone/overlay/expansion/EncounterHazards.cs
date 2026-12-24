using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        readonly Hazard hazard=new Hazard();
        Mesh hazardMesh;
        MeshRenderer hazardDraw;
        float repulse,nextScar;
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
            // No added field in a tutorial, Bridge rematch, long combo, or
            // first turn. Lower world grades introduce this in phase two.
            if(!Hazard.LeavesScar(design)||actor.MonsterIndex>=350000||extended||
               turn<1||age<nextScar||plan.beats>3||chapterClock.Pending||
               (design>=15&&difficulty<5&&chapter==0))return;
            hazard.Mark(design,plan.origin,plan.prey,plan.forward,hand);
            nextScar=age+Mathf.Max(8.6f,13.4f-.245f*difficulty-.74f*chapter);
        }
        void HazardStep(float dt,bool alive,bool pinned){
            if(prelude||!fill||(!hazard.Active&&design!=14))return;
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
            Vector3 feet=player.CachedTransform.position;
            bool visible=hazard.Formed&&Camera.main!=null&&hazardDraw.enabled&&hazardDraw.isVisible;
            bool burning=hazard.Burning,scar=hazard.Scar;
            int rate=hazard.Advance(dt,visible,feet);
            if(!burning&&hazard.Burning)Cue(1,.58f,.83f+.1f*hazard.beat);
            // If an attack lands at nearly the same time, the scar is
            // cosmetic for that contact. Never deliver an overlapping hit.
            if(casting&&((scar&&Mathf.Abs(timer-plan.warning)<.46f)||
               (plan.Twin&&(plan.Link||timer<plan.warning+.38f))))rate=0;
            if(design==14)solarAge=hazard.SunAge;
            // Keep the shrinking sun visible and advancing. Its contact may
            // not stack with an authored rush or punish the same dodge.
            if(passage.active&&(Mathf.Abs(timer-plan.warning)<.49f||
                (plan.beat>0&&timer<.33f)))rate=0;
            // A new field stays silent until the wave itself arrives.
            if(rate>0&&repulse<=0){
                FloorHit(actor,player,feet-hazard.zone.center,rate,lens);
                repulse=.62f;
            }
            repulse=Mathf.Max(0,repulse-dt);
            if(!hazard.Active){StopHazard();return;}
            if(!hazard.Formed){hazardDraw.enabled=false;return;}
            if(lens!=null&&design!=14)lens.Wide(.19f);
            PaintHazard();
        }
        float solarAge;

        internal static void FloorHit(MonsterController source,PlayerController hero,
                                      Vector3 direction,int rate,CombatView view){
            if(hero==null||hero.Status==null||hero.Status.IsGroggy||hero.IsNetPlayer()||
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
            float heat=hazard.Travel;
            // A moving crest occupies only its present position. Never
            // draw the future damage silhouette on the ground.
            float front=heat*heat*(3-2*heat);
            float edge=.073f/(z.Lane?z.width*2:z.radius-z.inner);
            bool scar=hazard.Scar,active=hazard.time>=hazard.Warmup;
            // Pale gold arcs are lightning. Midnight violet is the shadow
            // wedge. Copper flame tongues rise only after ignition.
            bool arc=design==6||design==11;
            bool shade=design==3||design==10||design==13;
            bool blaze=design==5||design==7||design==9||design==16;
            Color32 rim=arc?new Color32(255,209,78,240):shade?new Color32(207,113,236,239):
                        new Color32(255,(byte)(74+heat*87),22,237);
            Color32 wash=arc?new Color32(254,173,38,(byte)(active?132:40)):
                         shade?new Color32(111,52,197,(byte)(active?148:54)):
                         new Color32(255,33,3,(byte)(active?127:19+heat*31));
            for(int i=0;i<=n;i++){
                float u=i/(float)n;
                Vector3 a=(z.Lane?z.Point(0,u):z.Point(u,0))-z.center;
                Vector3 b=(z.Lane?z.Point(1,u):z.Point(u,1))-z.center;
                if(!active){
                    // Launch from one end of a line or the inner radius
                    // of a ring. The Sun closes inward from the outer edge.
                    float climb=4*front*(1-front);
                    if(z.Lane){
                        float step=Mathf.Lerp(Mathf.Max(0,front-.12f),front,u);
                        a=z.Point(0,step)-z.center;b=z.Point(1,step)-z.center;
                    }else{
                        float r=design==14?1-front:front;
                        float back=design==14?Mathf.Min(1,r+.1f):Mathf.Max(0,r-.1f);
                        a=z.Point(u,Mathf.Min(back,r))-z.center;
                        b=z.Point(u,Mathf.Max(back,r))-z.center;
                    }
                    Vector3 rise=Y*(climb*(.26f+.13f*Mathf.Sin(age*16+u*Tau*6)));
                    a+=rise;b+=rise;
                }
                float glow=.54f+.46f*Mathf.Sin(age*11+u*Tau*9);
                float pulse=design==1?Mathf.Lerp(.12f,.88f,heat):design==14?.042f:.5f;
                float height=heat*glow*.16f;
                if(scar){
                    float flicker=.5f+.5f*Mathf.Sin(age*19+u*Tau*17);
                    if(arc)pulse+=.21f*Mathf.Sin(age*21+u*Tau*19);
                    if(blaze)pulse+=.105f*Mathf.Sin(age*9+u*Tau*7);
                    height=active?(blaze?.18f+.67f*glow*flicker:arc?.12f+.38f*flicker:.08f+.36f*glow):.05f*heat;
                }
                if(!active){
                    edge=.2f;pulse=.5f;
                    height=.13f+.24f*glow;
                }
                int k=i*6;
                bands[k]=a;bands[k+1]=Vector3.Lerp(a,b,edge);
                bands[k+2]=Vector3.Lerp(a,b,pulse-edge*.53f)+Y*height;
                bands[k+3]=Vector3.Lerp(a,b,pulse+edge*.53f)+Y*height;
                bands[k+4]=Vector3.Lerp(a,b,1-edge);bands[k+5]=b;
                bandColors[k]=bandColors[k+5]=rim;
                bandColors[k+1]=bandColors[k+4]=wash;
                bandColors[k+2]=bandColors[k+3]=arc?new Color32(255,248,197,(byte)(active?255:84+heat*84)):
                    shade?new Color32(231,181,253,(byte)(active?251:64+heat*79)):
                    new Color32(255,(byte)(98+113*glow),53,(byte)(active?240:65+heat*105));
            }
            hazardMesh.vertices=bands;hazardMesh.colors32=bandColors;
            hazardMesh.RecalculateBounds();hazardDraw.enabled=true;
        }
        void CloseHazard(){
            StopHazard();
            hazardDraw=null;hazardMesh=null;
            if(fire!=null)Destroy(fire);
            fire=null;sunrise=false;solarAge=repulse=nextScar=0;
        }
    }
}
