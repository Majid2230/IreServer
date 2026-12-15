using System;
using System.Collections;
using UnityEngine;

namespace Ire
{
    // Mounted on the original camp. Its Arena button now has a local destination.
    public sealed partial class Crossroads : MonoBehaviour
    {
        static Crossroads current;
        static Texture2D sheet;
        static Color gold = Ink(0xf3c477), paper = Ink(0xefe4d5), blue = Ink(0x94ced0);
        static Color Ink(int n) {return new Color32((byte)(n>>16),(byte)(n>>8),(byte)n,255);}
        bool showing, waiting, error;
        float shifted;
        int seq,kind,art,pos,hp,cap,foe,maximum;
        string title,status,hint,board,red;
        string[] actions;
        GUIStyle face,touch;
        CampMgr camp;
        public static bool Active(){return current!=null && current.showing;}
        public static void Mount(CampMgr c){
            current=c.GetComponent<Crossroads>();
            if(current==null)current=c.gameObject.AddComponent<Crossroads>();
            current.camp=c;
            if(c.arena!=null) c.arena.IsEnabled=true;
            if(c.arenaCondition!=null)c.arenaCondition.IsVisible=false;
        }
        public static void Open(CampMgr c){
            if(Active()||c==null||c.IsTutorial||PopupMgr.curPopup!=null)return;
            if(current==null)Mount(c);
            current.showing=true;
            current.actions=null;
            current.Send(-1);
        }
        void Update(){
            if(!showing)return;
            if(Input.GetKeyUp(KeyCode.Escape)){
                if(kind==3&&bout!=null&&!error)paused=!paused;
                else Exit();
            }
            if(showing&&kind==3)Drive();
        }
        void Send(int tap){if(!waiting)StartCoroutine(Fetch(tap));}
        IEnumerator Fetch(int tap){
            waiting=true;
            error=false;
            var packet="{\"pid\":91525,\"packet\":{\"profile\":\""+LocalServices.Profile()+"\",\"seq\":"+seq+",\"tap\":"+tap+",\"build\":26"+(tap==220?",\"moves\":\""+pending+"\"":"")+"}}";
            var bytes=System.Text.Encoding.UTF8.GetBytes(packet);
            using(var w=new WWW(LocalServices.Region,bytes)){
                float until=Time.realtimeSinceStartup+12f;
                while(!w.isDone && Time.realtimeSinceStartup<until)yield return null;
                try {
                    if(!w.isDone || !String.IsNullOrEmpty(w.error))throw new Exception();
                    var fields=w.text.Split('|');
                    if(fields.Length!=14)throw new Exception();
                    seq=int.Parse(fields[0]);kind=int.Parse(fields[1]);title=fields[2];
                    status=fields[3];hint=fields[4];art=int.Parse(fields[5]);
                    actions=fields[6].Split('^');board=fields[7];red=fields[8];
                    pos=int.Parse(fields[9]);hp=int.Parse(fields[10]);cap=int.Parse(fields[11]);
                    foe=int.Parse(fields[12]);maximum=int.Parse(fields[13]);
                    shifted=Time.realtimeSinceStartup;
                    if(kind==3&&showing)Begin();
                    else Done();
                }catch(Exception ex){Debug.LogWarning(ex.ToString());error=true;Debug.LogWarning("[Solo] Could not refresh the board.");}
            }
            waiting=false;
        }
        static void Rectangle(float x,float y,float w,float h,Color tone){
            GUI.color=tone;GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);GUI.color=Color.white;
        }
        static void Stamp(int i,float x,float y,float size){
            if(i<0 || i>=24 || sheet==null)return;
            GUI.DrawTextureWithTexCoords(new Rect(x,y,size,size),sheet,
                new Rect((i%8)/8f,(2-i/8)/3f,.125f,1f/3f));
        }
        void Text(float x,float y,float w,float h,string text,int size,Color color){
            face.fontSize=size;
            face.normal.textColor=color;
            GUI.Label(new Rect(x,y,w,h),text,face);
        }
        bool Button(float x,float y,float w,float h,string text,int stamp){
            Rect rect=new Rect(x,y,w,h);
            bool over=rect.Contains(Event.current.mousePosition);
            Rectangle(x,y,w,h,over ? gold : Ink(0x785742));
            Rectangle(x+2,y+2,w-4,h-4,over ? Ink(0x4b3131) : Ink(0x261f29));
            Rectangle(x+6,y+5,3,h-10,over ? gold : Ink(0x9e5340));
            float pad=stamp<0?0:Mathf.Min(54,h-5);
            if(stamp>=0)Stamp(stamp,x+14,y+(h-pad)/2,pad);
            Text(x+pad+10,y,w-pad-17,h,text,Mathf.Min(25,Mathf.FloorToInt((w-pad-18)*1.7f/Mathf.Max(text.Length,1))),paper);
            return GUI.Button(rect,"",touch);
        }
        void Meter(float x,float y,float w,int n,int limit,Color c,string label){
            Rectangle(x,y+25,w,11,Ink(0x342934));
            if(limit>0)Rectangle(x,y+25,w*n/limit,11,c);
            Text(x,y-7,w,29,label+"   "+n+" / "+limit,21,paper);
        }
        float pulse {get{return 0.5f+Mathf.Sin(Time.realtimeSinceStartup*3.2f)*.5f;}}
        void Home(){
            Rectangle(70,134,331,316,Ink(0x251d28));
            Rectangle(75,139,321,306,Ink(0x171520));
            Rectangle(92,420,290,3,Ink(0x594036));
            Stamp(art,104,152-pulse*5,264);
            if(art>=1 && art<=7 && actions.Length>1 && actions[1]=="Votive Lantern")Stamp(17,85,305,84);
            if(art==23&&Button(83,261,307,80,"Journal",17)){Exit();Journey.Show();return;}
            if(art==23&&Button(83,356,307,80,"Real time",19))Send(200);
            int count=actions.Length;
            float h=Mathf.Min(78,372/count);
            for(int i=0;i<count;i++){
                int badge=-1;
                if(art==23&&i<4)badge=new int[]{17,11,1,20}[i];
                if(art==8&&i<3)badge=8+i;
                if(art>=1&&art<=7&&i<5&&actions.Length>1)badge=new int[]{art,actions[1]=="Votive Lantern"?17:0,21,19,-1}[i];
                if(Button(443,292+(i-count*.5f)*h,444,h-8,actions[i],badge))Send(i);
            }
        }
        void Map(){
            int[] tones={0x21414a,0x56312a,0x392d52,0x343145};
            Color stone=Ink(tones[art]);
            for(int i=0;i<45;i++){
                float x=36+i%9*74,y=109+i/9*74;
                char c=board[i];
                if(c=='#'){
                    Rectangle(x,y+4,70,65,Ink(0x1b1922));
                    Rectangle(x,y+4,70,5,Ink(0x24232e));
                    continue;
                }
                bool reach=Math.Abs(i%9-pos%9)+Math.Abs(i/9-pos/9)<=1;
                bool danger=red[i]=='1';
                Rectangle(x,y,71,71,danger?Ink(0xea624e):i==pos?gold:reach?blue:Ink(0x4a4144));
                Rectangle(x+3,y+3,65,64,danger?Color.Lerp(Ink(0x7d2c34),Ink(0x993638),pulse):stone);
                Rectangle(x+4,y+4,63,2,new Color(1f,1f,1f,.1f));
                int icon=c=='E'?8+art:c=='B'?12:c=='S'?13:c=='G'?14:c=='M'?15:c=='X'?16:c=='!'?19:-1;
                if(c=='~')for(int q=0;q<3;q++)Rectangle(x+8+q*5,y+20+q*11,34,4,blue);
                if(i==pos)icon=0;
                if(icon>=0)Stamp(icon,x+2,y+1-(i==pos?pulse*3:0),66);
                if(reach && GUI.Button(new Rect(x,y,73,73),"",touch))Send(100+i);
            }
            Meter(728,128,190,hp,cap,gold,"HP");
            if(foe>0)Meter(728,194,190,foe,maximum,Ink(0xd34c44),"Foe");
            Text(715,239,214,78,"Tap a lit tile\nRed deals 2",23,blue);
            for(int i=0;i<2;i++)if(Button(718,318+i*81,205,70,actions[i],-1))Send(i);
        }
        void Battle(){
            float recoil=Mathf.Max(0,1-(Time.realtimeSinceStartup-shifted)*4);
            Meter(100,112,310,hp,cap,gold,"YOU");Meter(550,112,310,foe,maximum,Ink(0xd34c44),"RIVAL");
            Rectangle(88,369,784,4,Ink(0x755346));
            Stamp(0,141+recoil*63,157-pulse*6,211);
            Stamp(art,593+recoil*35,157-(1-pulse)*6,211);
            if(pos>0)Stamp(17,422,210+4*pulse,116);
            else Text(400,220,160,90,"VS",35,gold);
            for(int i=0;i<5;i++)if(Button(18+i*186,397,177,76,actions[i],-1))Send(i);
        }
        void Backdrop(){
            Rectangle(0,0,960,570,Ink(0x100e16));
            Rectangle(0,3,960,3,Ink(0x8b6348));
            Rectangle(0,494,960,2,Ink(0x59413b));
            for(int i=0;i<13;i++) {
                float y=485-(Time.realtimeSinceStartup*13+41*i)%375;
                Rectangle(15+(i*253)%930,y,3,4,new Color(1f,.62f,.28f,.28f));
            }
        }
        void OnGUI(){
            if(!showing)return;
            if(face==null){
                face=new GUIStyle(GUI.skin.label);face.alignment=TextAnchor.MiddleCenter;
                face.fontStyle=FontStyle.Bold;face.wordWrap=true;face.padding=new RectOffset(0,0,0,0);
                touch=new GUIStyle();
            }
            if(sheet==null)using(var stream=typeof(Crossroads).Assembly.GetManifestResourceStream("Ire.Tokens.png")){
                sheet=new Texture2D(2,2,TextureFormat.RGBA32,false);
                sheet.LoadImage(new System.IO.BinaryReader(stream).ReadBytes((int)stream.Length));
                sheet.filterMode=FilterMode.Point;
            }
            var old=GUI.matrix;var tint=GUI.color;int depth=GUI.depth;
            GUI.depth=-5000;
            bool live=kind==3&&bout!=null&&!error;
            if(!live)Rectangle(0,0,Screen.width,Screen.height,Ink(0x100e16));
            float scale=Mathf.Min(Screen.width/960f,Screen.height/570f);
            GUI.matrix=Matrix4x4.TRS(new Vector3((Screen.width-960*scale)/2,(Screen.height-570*scale)/2,0),Quaternion.identity,new Vector3(scale,scale,1));
            if(live)Live();
            else{
            Backdrop();
            if(Button(806,17,135,66,"Camp",-1))Exit();
            if(waiting)Text(15,18,155,60,"Saving...",20,blue);
            if(error){
                Text(110,145,740,120,"The local server did not respond.\nReconnect to the Mac and reload the saved turn.",26,paper);
                if(Button(286,315,388,78,"Reconnect",-1))Send(pending!=null?220:-1);
            }else if(actions!=null){
                Text(160,9,640,52,title,36,gold);
                Text(106,61,684,36,status,22,blue);
                if(kind==0)Home();
                else if(kind==1)Map();
                else Battle();
                Text(18,498,924,68,hint,24,paper);
            }
            }
            GUI.matrix=old;GUI.color=tint;GUI.depth=depth;
        }
    }
}
