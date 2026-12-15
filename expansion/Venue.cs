using UnityEngine;
namespace Ire
{
    public sealed partial class BossArt
    {
        bool venueChecked;
        Material paving;
        MeshRenderer pavingDraw;
        // The decorative ground is world-anchored. Hide it when the host
        // is pooled, even if the controller is reused before destruction.
        void OnDisable(){
            if(pavingDraw!=null)pavingDraw.enabled=false;
            HideLights();
        }
        void OnEnable(){
            if(pavingDraw!=null)pavingDraw.enabled=true;
        }
        // Anchor one decorative mesh in the world. Never add colliders,
        // attach it to either combatant, or put objectives outside the arena.
        void OpenVenue(Vector3 source,Vector3 target){
            if(venueChecked)return;
            venueChecked=true;
            if(actor.MonsterIndex>=182000 && actor.MonsterIndex<=182002)return;
            try{
                var origin=Util.GetGroundContact((source+target)*.5f);
                if(!Util.IsOnGround(origin))return;
                for(int j=0;j<8;j++){
                    float angle=Tau*j/8f;
                    Vector3 sample=origin+V(Mathf.Sin(angle)*6.22f,0,Mathf.Cos(angle)*6.22f);
                    if(!Util.IsOnGround(sample)||Mathf.Abs(Util.GetGroundContact(sample).y-origin.y)>.045f)return;
                }
                VenueBuild();
                if(points.Count==0||points.Count>65535||points.Count!=texels.Count)return;
                var mesh=new Mesh();
                meshes.Add(mesh);
                mesh.name="Encounter relief "+design;
                int[] tri=new int[points.Count];
                for(int i=0;i<tri.Length;i++)tri[i]=i;
                mesh.vertices=points.ToArray();mesh.uv=texels.ToArray();mesh.triangles=tri;
                mesh.RecalculateNormals();mesh.RecalculateBounds();
                var go=new GameObject(mesh.name);
                parts.Add(go);
                go.layer=actor.gameObject.layer;
                go.transform.position=origin;
                Vector3 along=target-source;along.y=0;
                if(along.sqrMagnitude>.01f)go.transform.rotation=Quaternion.LookRotation(along);
                go.AddComponent<MeshFilter>().sharedMesh=mesh;
                var draw=go.AddComponent<MeshRenderer>();
                pavingDraw=draw;
                draw.receiveShadows=false;
                draw.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
                paving=new Material(finish);
                draw.sharedMaterial=paving;
                ShadeVenue();
            }catch(System.Exception ex){
                if(pavingDraw!=null)pavingDraw.enabled=false;
                pavingDraw=null;
                Debug.LogWarning("[Ire] relief "+ex.Message);
            }finally{points.Clear();texels.Clear();}
        }
        void ShadeVenue(){
            if(paving==null)return;
            var tone=RGB(accents[design]);
            paving.color=Color.Lerp(new Color(.26f,.23f,.23f,1),tone,.08f+.12f*chapter);
            if(paving.HasProperty("_Emission"))
                paving.SetColor("_Emission",tone*(.09f+.047f*chapter));
            paving.mainTextureOffset=new Vector2(chapter==2?.5f:0,0);
        }
        void CloseVenue(){
            if(pavingDraw!=null)pavingDraw.enabled=false;
            pavingDraw=null;
            if(paving!=null)Destroy(paving);
            paving=null;venueChecked=false;
        }
    }
}
