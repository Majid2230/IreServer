using UnityEngine;
using System.Collections.Generic;

namespace Ire
{
    public sealed class WesternVigil : MonoBehaviour
    {
        readonly List<Material> tinted=new List<Material>();
        readonly List<Color> originals=new List<Color>();


        public static void Attach(MonsterController who)
        {
            var coat=who.GetComponent<WesternVigil>();
            if(coat==null) coat=who.gameObject.AddComponent<WesternVigil>();
            coat.enabled=true;
        }

        void LateUpdate()
        {
            if(tinted.Count!=0) return;
            foreach(var mesh in GetComponentsInChildren<SkinnedMeshRenderer>(true))
                foreach(Material mat in mesh.materials)
                {
                    if(mat==null || !mat.HasProperty("_Color") || tinted.Contains(mat)) continue;
                    tinted.Add(mat);
                    originals.Add(mat.color);
                    mat.color=mat.color*new Color(.64f,.43f,1f,1f);
                }
        }

        void OnDisable()
        {
            for(int i=0;i<tinted.Count;i++) if(tinted[i]!=null) tinted[i].color=originals[i];
            tinted.Clear(); originals.Clear();
        }

    }

    // Only the Western variant takes the dusk tint. Preserve the source
    // texture and the original widget color when this slot is recycled.
    public sealed class ShadowTone : MonoBehaviour
    {
        Color32 color;
        bool painted;
        public static void Bind(dfTextureSprite ui,Texture texture,SDataMonster monster)
        {
            var tone=ui.GetComponent<ShadowTone>();
            if(tone!=null && tone.painted){
                ui.Color=tone.color;
                tone.painted=false;
            }
            ui.Texture=texture;
            if(monster==null||monster.Index!=183547)return;
            if(tone==null)tone=ui.gameObject.AddComponent<ShadowTone>();
            tone.color=ui.Color;
            tone.painted=true;
            ui.Color=new Color32(181,173,255,tone.color.a);
        }
    }
}
