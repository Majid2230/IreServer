using System;
using UnityEngine;

namespace Ire
{
    // The camp prefab supplies three scroll panels. Reuse each panel and its
    // native bindings for a second bank, including return from a restored run.
    public sealed class RiftDeck : MonoBehaviour
    {
        static int bank;
        static readonly string[] second = { "IV  Tide", "V  Forge", "VI  Eclipse" };
        readonly string[] first = new string[3];
        CrackSection section;
        GUIStyle caption;

        public static string Frame(string rarity)
        {
            // Util prefixes Frame_Item_. RarityFrames handles the two new
            // names on the target sprite, panel, or collection button.
            return rarity;
        }
        public static int SceneStep(int step) { return step > 5 ? 5 : step; }
        public static byte Restore(byte tab)
        {
            bank = tab >= 3 && tab < 6 ? 3 : 0;
            return (byte)(tab % 3);
        }
        public static void Open(CrackSection s)
        {
            if (s.root == null) return;
            var deck=s.root.GetComponent<RiftDeck>();
            if (deck == null) deck = s.root.AddComponent<RiftDeck>();
            deck.section=s;
            bank=0;
        }
        public static void Enter(CrackTabControl tab)
        {
            if (CampMgr.Instance.IsTutorial) bank = 0;
            tab.difficulty=1+(tab.difficulty-1)%3+bank;
            var s=CampMgr.Instance.CurSection as CrackSection;
            if(s == null || s.root == null) return;
            var d=s.root.GetComponent<RiftDeck>();
            if(d!=null)d.Labels();
        }
        void Labels()
        {
            if(section==null || section.controller==null || section.controller.strip==null)return;
            var buttons=section.controller.strip.Controls;
            for(int k=0;k<3&&k<buttons.Count;k++){
                var b=buttons[k] as dfButton;
                if(b==null)continue;
                if(first[k]==null) first[k]=b.Text;
                b.Text=bank==0?first[k]:second[k];
            }
        }
        void OnGUI()
        {
            if(section==null || section.panel_crack==null || !section.panel_crack.IsVisible ||
                section.crackInfo.IsVisible || section.tab_control==null ||
                CampMgr.Instance==null || CampMgr.Instance.CurSection!=section ||
                CampMgr.Instance.IsTutorial || PopupMgr.curPopup!=null)return;
            if(caption==null){
                caption=new GUIStyle(GUI.skin.label);
                caption.alignment=TextAnchor.MiddleCenter;
                caption.fontStyle=FontStyle.Bold;
                caption.padding=new RectOffset(1,1,0,0);
                caption.wordWrap=false;
            }
            float w=Screen.width, h=Screen.height;
            // Match the native tabs. This left-hand gap is reserved on the
            // 4:3 player, clear of the currency HUD and every scroll panel.
            caption.fontSize=Mathf.RoundToInt(Mathf.Max(10f, h*.028f));
            Color old=GUI.color;
            Color edge=bank==0?new Color(.67f,.53f,.32f,1f):new Color(.49f,.73f,.72f,1f);
            Rect r=new Rect(w*.023f,h*.856f,w*.257f,h*.077f);
            GUI.color=edge;
            GUI.DrawTexture(r,Texture2D.whiteTexture);
            GUI.color=new Color(.106f,.088f,.071f,1f);
            GUI.DrawTexture(new Rect(r.x+1,r.y+1,r.width-2,r.height-2),Texture2D.whiteTexture);
            GUI.color=Color.white;
            caption.normal.textColor=bank==0?new Color(.97f,.84f,.61f):new Color(.69f,.92f,.97f);
            bool flip=GUI.Button(r,bank==0?"Depths  IV - VI    >":"<    Depths  I - III",caption);
            GUI.color=old;
            if(flip){
                bank=3-bank;
                section.InitialCrack=null;
                Labels();
                section.tab_control.Reset();
                section.tab_control.ResetScroll();
            }
        }
    }
}
