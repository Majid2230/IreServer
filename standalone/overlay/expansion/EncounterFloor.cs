using System;
using UnityEngine;

namespace Ire
{
    public sealed partial class BossArt
    {
        MeshRenderer warningRenderer;
        Mesh warningMesh;
        Material warningMat;
        bool fill,particle;
        Vector3[] floorPoints;
        Color32[] floorColors;
        int[] floorIndices;
        int cursor;
        MeshRenderer[] visibleBody;
        bool OnScreen(){
            var camera=Camera.main;
            if(camera==null||body==null||visibleBody==null)return false;
            // A shadow or a pooled ground mesh must never arm a strike.
            var point=camera.WorldToViewportPoint(body.position+Y*1.15f);
            if(point.z<=0f||point.x<0f||point.x>1f||point.y<0f||point.y>1f)return false;
            for(int i=0;i<visibleBody.Length;i++){
                var part=visibleBody[i];
                if(part!=null&&part.enabled&&part.isVisible)return true;
            }
            return false;
        }
        void OpenWarning(){
            visibleBody=body.GetComponentsInChildren<MeshRenderer>(true);
            Shader s=Shader.Find("Sprites/Default");
            if(s==null||!s.isSupported)s=Shader.Find("Particles/Additive");
            if(s==null||!s.isSupported)s=Shader.Find("Legacy Shaders/Particles/Additive");
            fill=s!=null&&s.isSupported;
            if(!fill)s=finish.shader;
            warningMat=new Material(s);
            warningMat.mainTexture=Texture2D.whiteTexture;
            particle=warningMat.HasProperty("_TintColor");
            var ground=new GameObject("Rift attack");
            parts.Add(ground);
            ground.layer=actor.gameObject.layer;
            ground.transform.SetParent(actor.transform,false);
            warningMesh=new Mesh();
            meshes.Add(warningMesh);
            ground.AddComponent<MeshFilter>().sharedMesh=warningMesh;
            warningRenderer=ground.AddComponent<MeshRenderer>();
            warningRenderer.sharedMaterial=warningMat;
            warningRenderer.enabled=false;
            warningRenderer.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            warningRenderer.receiveShadows=false;
        }
        void CloseWarning(){
            CloseStrokes();
            visibleBody=null;
            if(warningRenderer!=null)warningRenderer.enabled=false;
            if(warningMat!=null)Destroy(warningMat);
            warningRenderer=null;warningMesh=null;warningMat=null;
            floorPoints=null;floorColors=null;floorIndices=null;
        }
        void Tile(Vector3 a,Vector3 b,Vector3 c,Vector3 d,byte alpha){
            int v=cursor*4,j=cursor*6;
            floorPoints[v]=a;floorPoints[v+1]=b;floorPoints[v+2]=c;floorPoints[v+3]=d;
            var color=new Color32(255,255,255,alpha);
            for(int k=0;k<4;k++)floorColors[v+k]=color;
            floorIndices[j]=v;floorIndices[j+1]=v+2;floorIndices[j+2]=v+1;
            floorIndices[j+3]=v;floorIndices[j+4]=v+3;floorIndices[j+5]=v+2;
            cursor++;
        }
        static int Slices(StrikeZone z){return z.Lane?1:Mathf.Max(6,Mathf.CeilToInt(z.halfAngle/3.75f));}
        void PaintImpact(){
            if(!landed)return;
            // In world space even while the controller turns to track a dodge.
            int size=0;
            for(int k=0;k<plan.count;k++){
                var z=plan.zones[k];
                size+=Slices(z)*((fill?1:0)+1+(z.Lane||z.inner>0?1:0));
                if(z.Lane||z.halfAngle<180)size+=2;
            }
            if(floorPoints==null||floorPoints.Length!=size*4){
                floorPoints=new Vector3[size*4];floorColors=new Color32[size*4];floorIndices=new int[size*6];
            }
            cursor=0;
            for(int k=0;k<plan.count;k++){
                StrikeZone z=plan.zones[k];z.center-=plan.origin;
                int n=Slices(z);
                float edge=.061f/(z.radius-z.inner);
                for(int j=0;j<n;j++){
                    float lo=j/(float)n,hi=(j+1)/(float)n;
                    Vector3 a=z.Point(lo,0),b=z.Point(hi,0),c=z.Point(hi,1),d=z.Point(lo,1);
                    if(fill)Tile(a,b,c,d,(byte)52);
                    Tile(z.Point(lo,1-edge),z.Point(hi,1-edge),c,d,255);
                    if(z.Lane || z.inner>0)Tile(a,b,z.Point(hi,edge),z.Point(lo,edge),255);
                }
                if(z.Lane||z.halfAngle<180){
                    float e=z.Lane?.041f/z.width:.048f/(z.radius*z.halfAngle*Mathf.Deg2Rad);
                    Tile(z.Point(0,0),z.Point(e,0),z.Point(e,1),z.Point(0,1),255);
                    Tile(z.Point(1-e,0),z.Point(1,0),z.Point(1,1),z.Point(1-e,1),255);
                }
            }
            warningMesh.Clear();
            warningMesh.vertices=floorPoints;warningMesh.colors32=floorColors;
            warningMesh.triangles=floorIndices;
            warningMesh.RecalculateBounds();
            if(!fill)warningMesh.RecalculateNormals();
            warningRenderer.enabled=true;
        }
        void ImpactColor(float contact,float draw,float t){
            var tf=warningRenderer.transform;
            tf.position=plan.origin+Y*.079f;
            tf.rotation=Quaternion.identity;
            // Cold silver is reserved for parries, including in the ice court.
            bool steel=plan.melee && !trial.active;
            Color baseColor=steel?new Color(.10f,.78f,1,1):new Color(.96f,.085f,.021f,1);
            Color light=Color.Lerp(baseColor,steel?new Color(.87f,1,1,1):new Color(1,.62f,.159f,1),draw*.44f+contact*.31f);
            if(landed)light=Color.Lerp(light,Color.white,.66f*(1-Ease(t/.26f)));
            light.a=1-.22f*(1-draw)-.89f*Ease(t/.34f);
            if(particle)warningMat.SetColor("_TintColor",light);
            else warningMat.color=light;
            if(!fill&&warningMat.HasProperty("_Emission"))warningMat.SetColor("_Emission",light);
        }
    }
}
