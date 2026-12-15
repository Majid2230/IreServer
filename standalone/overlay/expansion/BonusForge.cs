using System;
using System.Collections;
using System.Collections.Generic;
using BMNet;
using UnityEngine;

namespace Ire {
    // The server owns each paid preview until a player explicitly selects a
    // result. A timeout always leads to a free read, never a second purchase.
    public sealed class BonusForge : MonoBehaviour {
        static BonusForge current;
        static float guard;
        Barracks camp;
        SDataItem item;
        long serial,revision,character;
        int sequence,mask,limit;
        bool visible,known,busy;
        string note="";
        List<SkillData> own,offer;
        GUIStyle style,button;
        static readonly Color dark=new Color32(22,20,27,255),gold=new Color32(248,202,127,255),
            ink=new Color32(42,38,48,255),bright=new Color32(247,239,223,255),
            mint=new Color32(116,221,195,255),muted=new Color32(183,179,193,255);

        public static bool Blocked(){return (current!=null&&current.visible)||Time.realtimeSinceStartup<guard;}
        public static bool Open(Barracks source){
            if(source==null||source.CurItem==null||CampMgr.Instance==null||CampMgr.Instance.IsTutorial)return false;
            var bag=source.CurItem;
            var gear=SystemDataMgr.Instance.ItemMgr.Find(bag.item_index,false);
            if(gear==null||gear.Grade<16||gear.MaxSkillCount<1||
               (gear.Rarity!="Mythical"&&gear.Rarity!="Chaos"))return false;
            if(Blocked()||WebController.Instance==null)return true;
            var ui=source.GetComponent<BonusForge>();
            if(ui==null)ui=source.gameObject.AddComponent<BonusForge>();
            ui.useGUILayout=false; // Fixed Rect IMGUI only, including while closed.
            current=ui;ui.camp=source;ui.item=gear;ui.serial=bag.inven_sn;
            ui.character=WebController.Instance.character_sn;
            ui.limit=gear.Rarity=="Mythical"?1:(int)gear.Category==0?3:2;
            ui.visible=true;ui.known=false;ui.busy=false;ui.mask=0;ui.revision=0;
            ui.Request(-1);
            return true;
        }
        void Close(){visible=false;sequence++;busy=false;guard=Time.realtimeSinceStartup+.18f;}
        void OnDisable(){if(visible)Close();}
        bool Bound(){
            return camp!=null&&CampMgr.Instance!=null&&CampMgr.Instance.CurSection==camp&&camp.CurItem!=null&&
                camp.CurItem.inven_sn==serial&&camp.CurItem.item_index==item.Index&&WebController.Instance!=null&&
                WebController.Instance.character_sn==character;
        }
        void Update(){
            if(!visible)return;
            if(!Bound()||(!busy&&Input.GetKeyUp(KeyCode.Escape)))Close();
        }
        public static int CountLocks(int bits){
            int n=0;
            for(int b=bits;b>0;b>>=1)n+=b&1;
            return n;
        }
        public static int Price(int cost,int grade,int bits){return cost*(1+grade/5)*(1<<CountLocks(bits));}
        public static List<SkillData> Parse(string source){
            var list=new List<SkillData>();
            if(source.Length>0)foreach(string part in source.Split(',')){
                string[] values=part.Split(':');
                if(values.Length!=2||list.Count>=5)throw new FormatException();
                int index=int.Parse(values[0]),point=int.Parse(values[1]);
                if(index<0||index>39||point<1||point>51)throw new FormatException();
                foreach(var prior in list)if(prior.skill_index==index)throw new FormatException();
                list.Add(new SkillData{skill_index=index,skill_point=point});
            }
            return list;
        }
        void Request(int action){
            if(busy||(!known&&action>=0))return;
            busy=true;note="";
            StartCoroutine(Exchange(action,++sequence));
        }
        IEnumerator Exchange(int action,int seq){
            string text="{\"pid\":91547,\"packet\":{\"profile\":\""+LocalServices.Profile()+"\",\"character\":"+character+
                ",\"serial\":"+serial+",\"revision\":"+revision+",\"mask\":"+mask+",\"action\":"+action+"}}";
            using(var w=new WWW(LocalServices.Region,System.Text.Encoding.UTF8.GetBytes(text))){
                float until=Time.realtimeSinceStartup+12f;
                while(!w.isDone&&Time.realtimeSinceStartup<until)yield return null;
                if(seq!=sequence||!visible)yield break;
                if(!Bound()){Close();yield break;}
                try{
                    if(!w.isDone||!String.IsNullOrEmpty(w.error))throw new Exception();
                    var row=w.text.Split('|');
                    if(row.Length!=7||row[0]!="47")throw new FormatException();
                    long rev=long.Parse(row[1]);
                    int gems=int.Parse(row[2]),bits=int.Parse(row[3]);
                    var a=Parse(row[4]);var b=Parse(row[5]);
                    if(rev<0||gems<0||bits<0||bits>>a.Count!=0||CountLocks(bits)>limit||
                        a.Count<item.MinSkillCount||a.Count>item.MaxSkillCount||
                        (b.Count!=0&&b.Count!=item.MaxSkillCount))throw new FormatException();
                    var bag=Player.Instance.InvenMgr.FindEquipmentItem(serial);
                    if(bag==null||bag.item_index!=item.Index)throw new Exception();
                    revision=rev;mask=bits;own=a;offer=b;note=row[6];known=true;
                    Player.Instance.Gem=gems;CampMgr.Instance.SetPlayerData();
                    // Keep existing inventory and preset references alive.
                    bool changed=bag.items_skill.Count!=a.Count;
                    for(int i=0;!changed&&i<a.Count;i++)changed=a[i].skill_index!=bag.items_skill[i].skill_index||
                        a[i].skill_point!=bag.items_skill[i].skill_point;
                    if(changed){
                        bag.items_skill=new List<SkillData>(a);
                        camp.item_info.Close();
                        camp.SelectItem<InventoryData>(bag);
                    }
                }catch(Exception){
                    known=false;note="Couldn't sync the forge. Refresh to check the saved result.";
                }
                busy=false;
            }
        }
        static void Fill(float x,float y,float w,float h,Color c){
            GUI.color=c;GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);GUI.color=Color.white;
        }
        void Label(float x,float y,float w,float h,string s,int size,Color color){
            Label(x,y,w,h,s,size,color,TextAnchor.MiddleLeft);
        }
        void Label(float x,float y,float w,float h,string s,int size,Color color,TextAnchor align){
            style.fontSize=size;style.normal.textColor=color;style.alignment=align;
            GUI.Label(new Rect(x,y,w,h),s,style);
        }
        bool Press(float x,float y,float w,float h,string name,Color c,bool enabled=true){
            var tint=enabled&&!busy?c:muted;
            Fill(x,y,w,h,tint);Fill(x+2,y+2,w-4,h-4,dark);
            Label(x,y,w,h,name,18,tint,TextAnchor.MiddleCenter);
            return GUI.Button(new Rect(x,y,w,h),"",button)&&enabled&&!busy;
        }
        string Line(SkillData s){
            string title=Util.LocalizedNameString(((SkillType)s.skill_index).ToString());
            return title+"  +"+SoloWorkshop.Rank(s.skill_point)+"    ("+s.skill_point+" pt)";
        }
        void Draw(){
            Fill(16,14,928,512,dark);Fill(16,14,928,4,gold);
            Label(48,32,618,36,Util.LocalizedNameString(item.Localize)+"    /    "+item.Rarity,26,gold);
            Label(665,32,245,36,Player.Instance.Gem.ToString("N0")+" gems",19,bright,TextAnchor.MiddleRight);
            if(!known){
                Label(40,156,880,100,busy?"Loading saved bonuses…":note,20,bright,TextAnchor.MiddleCenter);
                if(Press(300,350,166,52,"Close",muted))Close();
                if(Press(490,350,166,52,"Refresh",gold))Request(-1);
                return;
            }
            bool compare=offer.Count>0;
            int n=CountLocks(mask);
            int max=Math.Min(limit,Math.Min(own.Count,item.MaxSkillCount-1));
            Label(50,80,340,28,"CURRENT BONUSES",16,muted);
            Label(397,80,147,28,n+" / "+max+" locked",16,gold,TextAnchor.MiddleCenter);
            Label(572,80,340,28,compare?"NEW BONUSES":"AFTER REROLL",16,muted);
            for(int k=0;k<item.MaxSkillCount;k++){
                float y=114+k*51;
                bool locked=(mask&(1<<k))!=0;
                Fill(38,y,884,48,locked?(Color)new Color32(65,53,39,255):ink);
                Label(50,y,338,48,k<own.Count?Line(own[k]):"Empty",17,k<own.Count?bright:muted);
                if(!compare&&k<own.Count){
                    if(Press(404,y+5,132,38,locked?"Unlock":"Lock",gold,locked||n<max)){
                        mask^=1<<k;note="";
                    }
                }else if(locked)Label(404,y,132,48,"Locked",17,gold,TextAnchor.MiddleCenter);
                Label(570,y,345,48,compare?Line(offer[k]):locked?"Kept with upgrades":"New bonus",17,
                    locked?gold:compare?mint:muted);
            }
            int price=Price(item.ReforgingSkillPrice,item.Grade,mask);
            Label(45,374,870,31,busy?"Saving…":note!=""?note:compare?
                "Already paid. Keep your current bonuses or take the new ones.":"Lock the bonuses you want to keep. Each lock doubles the price.",18,bright,TextAnchor.MiddleCenter);
            Label(45,405,870,29,compare?"Taking the new roll replaces unlocked bonuses and their upgrades.":
                "You pay for the preview even if you keep the current bonuses.",16,muted,TextAnchor.MiddleCenter);
            if(compare){
                if(Press(50,452,408,52,"Keep current",gold))Request(2);
                if(Press(490,452,420,52,"Take new bonuses",mint))Request(1);
            }else{
                if(Press(50,452,265,52,"Back",muted))Close();
                bool ready=Player.Instance.Gem>=price;
                if(Press(340,452,570,52,(ready?"Preview for ":"Need ")+price.ToString("N0")+" gems",gold,ready))Request(0);
            }
        }
        void OnGUI(){
            if(!visible)return;
            if(style==null){style=new GUIStyle(GUI.skin.label);style.fontStyle=FontStyle.Bold;
                style.wordWrap=true;style.padding=new RectOffset();button=new GUIStyle();}
            Matrix4x4 matrix=GUI.matrix;Color color=GUI.color;int depth=GUI.depth;
            try{
                GUI.depth=-5550;float w=Screen.width,h=Screen.height,k=Mathf.Min(w/960f,h/540f);
                Fill(0,0,w,h,new Color(.02f,.02f,.04f,.92f));
                GUI.matrix=Matrix4x4.TRS(new Vector3((w-960*k)/2,(h-540*k)/2,0),Quaternion.identity,new Vector3(k,k,1));
                Draw();
            }finally{GUI.matrix=matrix;GUI.color=color;GUI.depth=depth;}
        }
    }
}
