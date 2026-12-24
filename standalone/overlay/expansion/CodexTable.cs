using BMNet;
using UnityEngine;
namespace Ire
{
    // The camp prefab only contains the launch-era description rows.
    // Use the same permanent skills and level as the Codex and battle start.
    // All tiers fit on one view, including on devices with no mouse wheel.
    public sealed class CodexTable : MonoBehaviour
    {
        dfPanel host;
        int tier;
        string[][] rows;
        GUIStyle text;
        static readonly Color gold = new Color(.97f,.72f,.32f,1f);
        static readonly Color ink = new Color(.075f,.067f,.062f,1f);
        static readonly Color line = new Color(.37f,.30f,.213f,1f);
        static readonly Color on = new Color(.63f,.93f,.53f,1f);
        static readonly string[] columns = {"Level","Points","Max HP","Stamina","Physical","Elemental","Status"};

        static string Percent(float value){
            return value==0f ? "-" : "+"+Mathf.RoundToInt(value/100f)+"%";
        }

        public static void Open(CollectBooksMgr book,int current,int count){
            if(book==null || book.panelBuffDescription==null || count<=0 || count>100)return;
            var skills=SystemDataMgr.Instance.PlayerSkillMgr;
            var data=new string[count][];
            for(int i=0;i<count;i++){
                var skill=skills.FindBuff((SkillType)(300+i));
                if(skill==null || skill.Ability==null)return;
                var v=skill.Ability.SkillValues;
                if(v==null || v.Length<20)return;
                data[i]=new string[]{(i+1).ToString(),skill.MinValue.ToString(),
                    Percent(v[0]),Percent(v[1]),Percent(v[4]),Percent(v[7]),Percent(v[16])};
            }
            var panel=book.panelBuffDescription;
            var table=panel.GetComponent<CodexTable>();
            if(table==null)table=panel.gameObject.AddComponent<CodexTable>();
            table.host=panel;
            table.tier=current;
            table.rows=data;
            foreach(var old in book.arBuffLists)if(old!=null)old.IsVisible=false;
        }

        static void Band(float x,float y,float w,float h,Color tint){
            GUI.color=tint;
            GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);
            GUI.color=Color.white;
        }
        void Row(string[] data,float left,float y,float cell,float height,Color color){
            text.normal.textColor=color;
            for(int i=0;i<data.Length;i++)
                GUI.Label(new Rect(left+cell*i,y,cell,height),data[i],text);
        }
        void OnGUI(){
            if(host==null||!host.IsVisible||rows==null||PopupMgr.curPopup!=null||
               Event.current.type!=EventType.Repaint)return;
            if(text==null){
                text=new GUIStyle(GUI.skin.label);
                text.alignment=TextAnchor.MiddleCenter;
                text.wordWrap=false;
                text.padding=new RectOffset(0,0,0,0);
                text.margin=new RectOffset(0,0,0,0);
                text.fontStyle=FontStyle.Bold;
            }
            int depth=GUI.depth;
            Color original=GUI.color;
            try{
                GUI.depth=-5400;
                float h=Screen.height,w=Screen.width;
                float width=Mathf.Min(.96f*w,1.76f*h),x=(w-width)*.5f;
                float y=h*.144f,height=h*.727f;
                float head=h*.064f,r=(height-head)/(rows.Length+1),cell=width/7;
                Band(x-1,y-1,width+2,height+2,line);
                Band(x,y,width,height,ink);
                text.fontSize=Mathf.RoundToInt(.035f*h);
                text.normal.textColor=gold;
                string header=tier>0?"Codex Boost    /    Level "+tier:"Codex Boost";
                GUI.Label(new Rect(x,y,width,head),header,text);
                y+=head;
                text.fontSize=Mathf.RoundToInt(Mathf.Min(.61f*r,cell*.163f));
                Band(x,y,width,r,new Color(.19f,.149f,.11f,1f));
                Row(columns,x,y,cell,r,gold);
                for(int i=0;i<rows.Length;i++){
                    float top=y+(i+1)*r;
                    bool active=i+1==tier;
                    if(active){
                        Band(x,top,width,r,new Color(.101f,.192f,.112f,1f));
                        Band(x,top,Mathf.Max(2f,cell*.04f),r,on);
                    }else if((i&1)==1)Band(x,top,width,r,new Color(.119f,.106f,.094f,1f));
                    Row(rows[i],x,top,cell,r,active?on:Color.white);
                }
            }finally{GUI.depth=depth;GUI.color=original;}
        }
    }
}
