using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        // One transparent draw for the moving red halo and its rising embers.
        // Anchored to the visible torso, with no colliders or attack events.
        const int tongues=32;
        Mesh aura;
        Material bloodLight;
        Texture2D falloff;
        MeshRenderer flames;
        Vector3[] corners;
        Color32[] shades;
        void FreeAura(){
            if(flames!=null)flames.enabled=false;
            if(bloodLight!=null)Destroy(bloodLight);
            if(falloff!=null)Destroy(falloff);
            bloodLight=null;falloff=null;flames=null;aura=null;corners=null;shades=null;
        }
        void BuildAura(){
            var go=new GameObject("Enraged");
            go.layer=actor.gameObject.layer;
            go.transform.SetParent(body,false);
            aura=new Mesh();
            meshes.Add(aura);
            corners=new Vector3[tongues*4];shades=new Color32[tongues*4];
            var uv=new Vector2[corners.Length];
            var triangles=new int[tongues*6];
            for(int j=0;j<tongues;j++){
                int i=j*4,k=j*6;
                uv[i]=Vector2.zero;uv[i+1]=Vector2.up;uv[i+2]=Vector2.one;uv[i+3]=Vector2.right;
                triangles[k]=i;triangles[k+1]=i+1;triangles[k+2]=i+2;
                triangles[k+3]=i;triangles[k+4]=i+2;triangles[k+5]=i+3;
            }
            aura.vertices=corners;aura.uv=uv;aura.triangles=triangles;
            go.AddComponent<MeshFilter>().sharedMesh=aura;
            falloff=new Texture2D(32,32,TextureFormat.RGBA32,false);
            falloff.wrapMode=TextureWrapMode.Clamp;
            var pixels=new Color32[1024];
            for(int i=0;i<pixels.Length;i++){
                float x=(i%32-15.5f)/15.5f,y=(i/32-15.5f)/15.5f;
                float w=Mathf.Max(0,1-x*x-y*y);
                pixels[i]=new Color32(255,255,255,(byte)(255*w*w));
            }
            falloff.SetPixels32(pixels);falloff.Apply(false,true);
            bloodLight=new Material(warningMat.shader);
            bloodLight.mainTexture=falloff;
            flames=go.AddComponent<MeshRenderer>();
            flames.sharedMaterial=bloodLight;flames.receiveShadows=false;
            flames.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
        }
        void PaintAura(bool alive){
            if(!alive||phase<1||!fill){
                if(flames!=null)flames.enabled=false;
                return;
            }
            var cam=Camera.main;
            if(cam==null)return;
            if(aura==null)BuildAura();
            var view=cam.transform;
            Vector3 right=body.InverseTransformDirection(view.right);
            Vector3 up=body.InverseTransformDirection(view.up);
            Vector3 back=body.InverseTransformDirection(view.forward);
            Vector3 pivot=body.InverseTransformPoint(joints[design==12&&queen?16:0].position);
            float t=1-transition;
            float surge=Mathf.Sin(t*Mathf.PI);
            float gain=(phase==1?Ease(t*4):1)*(phase==2?1.22f:1f);
            float spread=.84f+girth[design]*.55f+.22f*surge;
            float flicker=.9f+.1f*Mathf.Sin(age*5.8f+design);
            for(int j=0;j<tongues;j++){
                int i=j*4;
                float a=age*(.50f+.041f*(j%7))+j*.618034f;
                float f=a-Mathf.Floor(a);
                float theta=j*2.39996f+.38f*Mathf.Sin(age*2+j);
                float side=Mathf.Cos(theta);
                bool spark=j>=19;
                float size=(.24f+.18f*(1-f))*spread;
                float level=Mathf.Sin(f*Mathf.PI);
                Vector3 at=pivot+right*(side*spread*(.56f+.25f*f))+
                    back*(.19f+.39f*Mathf.Sin(theta))+Y*(f*1.98f-.96f);
                Vector3 w=right*size,h=up*(size*1.82f)+right*(.086f*Mathf.Sin(theta+f*Tau));
                float alpha=level*gain*(.46f+.28f*surge);
                if(j==0){
                    at=pivot+back*.46f+Y*.13f;w=right*(1.56f*spread);h=up*(1.72f*spread);
                    alpha=gain*flicker*(.65f+.21f*surge);
                }else if(spark){
                    at+=Y*(.69f*f)+right*side*(.23f+.22f*surge);
                    w*=.065f;h*=.128f;alpha=level*gain;
                }
                corners[i]=at-w-h;corners[i+1]=at-w+h;
                corners[i+2]=at+w+h;corners[i+3]=at+w-h;
                var c=new Color32(255,(byte)(spark?88:6),(byte)(spark?25:12),
                                  (byte)(255*Mathf.Clamp01(alpha)));
                shades[i]=shades[i+1]=shades[i+2]=shades[i+3]=c;
            }
            aura.vertices=corners;aura.colors32=shades;aura.RecalculateBounds();
            flames.enabled=true;
        }
    }
}
