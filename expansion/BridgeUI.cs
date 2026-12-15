using BMNet;
using UnityEngine;

namespace Ire
{
    // The scene, retry controller and clear packet retain the original IDs.
    // Only the create request uses the upper decimal digits to select a route.
    public sealed partial class BridgeUI : MonoBehaviour
    {
        static BridgeUI current;
        static int route,league;
        static readonly string[] names={"Standard","Ember","Flank"};
        static readonly string[] goals={"Clear the floor","A or higher   /   50 s","B or higher   /   70 s"};
        static readonly string[] detail={
            "Original combat rules and rewards. Keep the usual milestone chests.",
            "Take 25% more damage. Your strikes deal 15% extra for 25 seconds, then 15% less.",
            "Frontal hits deal 28% less damage. Strike from the side or behind for 20% extra."};
        static readonly Color gold=new Color32(245,201,122,255),ivory=new Color32(242,236,218,255),
            mist=new Color32(179,186,201,255),dark=new Color32(20,19,29,255);
        static readonly Color[] ink={gold,new Color32(251,140,103,255),new Color32(117,220,209,255)};
        DespairUIMgr board;
        GUIStyle style,button;
        int cleared,best,seals,locked;
        bool claimed,visible;
        string next;

        static int Floor(){
            if(GameMgr.game_data==null)return 0;
            int floor=GameMgr.game_data.Index-270000;
            return floor>=1&&floor<=50?floor:0;
        }
        static bool Bound(){
            return route>0&&Floor()!=0&&GameMgr.game_data.QuestLevel==league;
        }
        public static bool Active(){return current!=null&&current.visible&&current.Listed();}
        public static byte League(byte level){
            return level==league?(byte)(level+route*100):level;
        }
        public static void Title(DespairHUD hud){
            int floor=Floor();
            if(floor==0)return;
            if(GameMgr.game_data.QuestLevel>=6)BridgeFights.Start(hud);
            string label=Bound()?names[route]:Util.LocalizedNameString("DESPAIR");
            if(GameMgr.game_data.QuestLevel>=6)
                label=LeagueName(GameMgr.game_data.QuestLevel)+(Bound()?"  "+names[route]:"");
            string title=label+"  "+string.Format(Util.LocalizedNameString("STEPNUMBER"),floor);
            if(hud.scene_name!=null)hud.scene_name.Text=title;
            if(hud.titlePanel==null)return;
            foreach(dfControl control in hud.titlePanel.Controls)
                if(control.name=="Title"&&control is dfLabel)((dfLabel)control).Text=title;
        }

        // Native damage calculation, parry, dodge, guard and quest recording
        // all run normally. Only direct hits on this solo floor are scaled.
        internal static void Incoming(PlayerController hero,Affect_Damage hit){
            if(route!=1||!Bound()||hit==null||!(hit.Creator is MonsterController)||
               hit.IsEvaded()||hit.IsDot||!(hit.GetPhysicalDamage()>0))return;
            var gm=Util.GetGameManager() as DespairMgr;
            if(gm!=null&&!gm.IsSuspend&&gm.LocalPlayer==hero)hit.DecreaseDamage(12500);
        }
        internal static void Outgoing(MonsterController enemy,Affect_Damage hit){
            if(!Bound()||!(hit.Creator is PlayerController)||hit.IsEvaded()||hit.IsDot||
               !(hit.GetPhysicalDamage()>0))return;
            var gm=Util.GetGameManager() as DespairMgr;
            if(gm==null||gm.IsSuspend||gm.LocalPlayer!=hit.Creator)return;
            Vector3 delta=hit.Creator.CachedTransform.position-enemy.CachedTransform.position;delta.y=0;
            float front=Vector3.Dot(delta.normalized,enemy.CachedTransform.forward);
            hit.DecreaseDamage(BridgeRules.Damage(route,gm.PlayTime,front));
        }
        // This local record never supplies a reward. The native success
        // dialog selects the next quest before our post-SetData call.
        static int Record(int level,int floor){
            if(WebController.Instance==null)return floor;
            string key="ire.bridge.best."+WebController.Instance.character_sn+"."+level;
            int high=PlayerPrefs.GetInt(key,0);
            if(floor>high){PlayerPrefs.SetInt(key,floor);PlayerPrefs.Save();return floor;}
            return high;
        }
        public static void Cleared(DespairSuccess success){
            int floor=Floor();
            if(floor>0)Record(GameMgr.game_data.QuestLevel,
                floor-(success.next!=null&&success.next.IsEnabled?1:0));
        }
        public static object Board(DespairUIMgr ui,object data){
            var state=data as Res_GetDespairList;
            if(state==null||ui==null)return data;
            var c=ui.GetComponent<BridgeUI>();
            if(c==null)c=ui.gameObject.AddComponent<BridgeUI>();
            current=c;c.visible=false;c.board=ui;
            league=(int)state.league_type;
            c.cleared=Mathf.Clamp(state.floor_status,0,50);
            c.best=Record(league,c.cleared);
            int flags=state.reset_count;
            state.reset_count=flags&65535;
            c.locked=((flags>>16)&3)-1;
            c.claimed=(flags&(1<<18))!=0;
            c.seals=(flags>>19)&63;
            route=Mathf.Max(0,c.locked);
            c.shards=false;c.pending=-1;
            DespairSlot.Read(c);
            c.next=c.cleared==50?"League complete":"Next chest  "+(c.cleared/5*5+5);
            return data;
        }
        bool Listed(){
            return board!=null&&board.panelDespairLists!=null&&board.panelDespairLists.IsVisible&&
                !board.panelInitialize.IsVisible&&!board.panelItemInfomation.IsVisible&&
                PopupMgr.curPopup==null&&CampMgr.Instance!=null&&!CampMgr.Instance.IsTutorial&&
                CampMgr.Instance.CurSection==board.section;
        }
        void OnDisable(){visible=false;}
        void Update(){if(visible&&(!Listed()||Input.GetKeyUp(KeyCode.Escape)))visible=false;}
        static void Bar(float x,float y,float w,float h,Color tint){
            GUI.color=tint;
            GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);
            GUI.color=Color.white;
        }
        void Text(float x,float y,float w,float h,string label,int size,Color color){
            style.fontSize=size;style.normal.textColor=color;
            GUI.Label(new Rect(x,y,w,h),label,style);
        }
        bool Tap(float x,float y,float w,float h,string label,Color color){
            Bar(x,y,w,h,color);
            Bar(x+2,y+2,w-4,h-4,dark);
            Text(x,y,w,h,label,18,color);
            return GUI.Button(new Rect(x,y,w,h),"",button);
        }
        void Menu(){
            Bar(20,18,920,504,dark);
            Bar(20,18,920,3,gold);
            Text(45,34,226,32,LeagueName(league)+"    /    "+cleared+" of 50",18,gold);
            Text(276,28,408,43,"Bridge of Despair",29,ivory);
            Text(686,34,224,32,"Seals    "+seals+" / 50",18,gold);
            for(int i=0;i<50;i++)
                Bar(51+i*17.2f,79,i%5==4?10:15,8,i<cleared?gold:(Color)new Color32(68,62,74,255));
            string heading=locked>=0?"Resume "+names[route]+" with the ticket already spent.":
                cleared==50?"League complete":claimed?"This floor's seal has already been earned.":
                "Floor "+(cleared+1)+"   /   Meet the Ember or Flank goal for a seal and +"+
                (seals%5==4?30:20)+"% gold and XP.";
            Text(40,99,880,36,heading,19,ivory);
            for(int i=0;i<3;i++){
                float x=48+i*292;
                Bar(x,151,280,236,new Color32(37,35,49,255));
                Bar(x,151,280,3,ink[i]);
                Text(x,163,280,35,names[i],24,ink[i]);
                Text(x,198,280,32,goals[i],18,ivory);
                Text(x+17,231,246,92,detail[i],16,mist);
                if(locked>=0||cleared==50){
                    Text(x,327,280,42,i==route?"Current route":"Unavailable",17,i==route?ink[i]:mist);
                }else if(Tap(x+17,327,246,43,i==route?"Selected":"Choose "+names[i],ink[i])){
                    route=i;visible=false;
                }
            }
            Text(55,399,850,33,"One seal per floor in each league. Every fifth seal pays 30% instead of 20%.",17,mist);
            Text(55,427,850,28,league>=6?"Each milestone pays once per league each week. Resetting keeps claimed rewards.":"Normal rewards still apply. The route stays active through Next and Retry.",16,mist);
            if(Tap(75,460,483,46,"Despair shards     /     "+DespairSlot.Balance+" fragments",ink[2])){
                shards=true;pending=-1;focus=DespairSlot.Selected>0?DespairSlot.Selected:1;
                if(!DespairSlot.Busy)DespairSlot.Read(this);
            }
            if(Tap(582,460,295,46,"Back to floors",gold))visible=false;
        }
        void OnGUI(){
            if(!Listed())return;
            if(style==null){
                style=new GUIStyle(GUI.skin.label);style.alignment=TextAnchor.MiddleCenter;
                style.fontStyle=FontStyle.Bold;style.wordWrap=true;
                style.padding=new RectOffset(0,0,0,0);button=new GUIStyle();
            }
            var matrix=GUI.matrix;var color=GUI.color;int depth=GUI.depth;
            GUI.depth=-5200;
            float w=Screen.width,h=Screen.height;
            if(!visible){
                var box=new Rect(.425f*w,.087f*h,.56f*w,.056f*h);
                Bar(box.x,box.y,box.width,box.height,dark);
                Bar(box.x,box.y+box.height-2,box.width,2,ink[route]);
                Text(box.x,box.y,box.width,box.height,
                   LeagueName(league)+"   /   Routes & shards    •    "+NextReward()+"    •    "+best+"/50",
                   Mathf.RoundToInt(Mathf.Max(10f,Mathf.Min(h*.025f,w*.017f))),ink[route]);
                if(GUI.Button(box,"",button)){visible=true;shards=false;pending=-1;}
            }else{
                Bar(0,0,w,h,new Color(.02f,.02f,.04f,.89f));
                float k=Mathf.Min(w/960f,h/540f);
                GUI.matrix=Matrix4x4.TRS(new Vector3((w-960*k)/2,(h-540*k)/2,0),
                                          Quaternion.identity,new Vector3(k,k,1));
                if(shards)ShardMenu();else Menu();
            }
            GUI.matrix=matrix;GUI.color=color;GUI.depth=depth;
        }
    }
}
