using System;
using System.Collections;
using BMNet;
using UnityEngine;

namespace Ire
{
    // Only the ARM64 activity exposes IrePad. A missing bridge leaves touch intact.
    public static class Gamepad
    {
        const int Cross=1, Circle=2, Square=4, Triangle=8, L1=16, R1=32,
            Options=64, Potion=128, R3=256, GuardHeld=512, TargetHeld=1024, Reset=2048;
        static int frame=-1, state, menuFrame=-1;
        static AndroidJavaClass bridge;
        static IntPtr read,change;
        const int Loading=0, Title=1, Browse=2, Dialog=3, Battle=4, Paused=5;
        static readonly jvalue[] context=new jvalue[1];
        static int route=-1, sequence, usedFrame=-1;
        static GameMgr game;
        static PlayerHUD hud;
        static CampMgr camp;
        static Section section;
        static Popup popup;
        static SCENE_ID scene;
        static bool overlay;

        public static void Install(SceneMgr mgr)
        {
            if(mgr!=null && mgr==SceneMgr.Instance) mgr.StartCoroutine(Track(mgr));
        }
        static IEnumerator Track(SceneMgr mgr)
        {
            // Also cover creation, results, tutorials and touch-only sections.
            while(mgr!=null && !unavailable) {
                yield return null;
                Sample();
            }
        }
        static void SetRoute()
        {
            var scenes=SceneMgr.Instance;
            var nextScene=scenes!=null && scenes.CurScene!=null ? scenes.CurScene.scene : SCENE_ID.Scene_None;
            var nextPopup=PopupMgr.curPopup;
            var nextSection=camp!=null ? camp.CurSection : null;
            bool blocked=camp!=null && Journey.Blocked();
            int next;
            if(nextPopup!=null && !blocked) next=Dialog;
            else if(nextScene==SCENE_ID.Scene_Update) next=Title;
            else if(nextScene==SCENE_ID.Scene_None || nextScene==SCENE_ID.Scene_Init ||
                    nextScene==SCENE_ID.Scene_Loading) next=Loading;
            else if(hud!=null && hud.menu!=null && hud.menu.IsVisible) next=Paused;
            else if(game!=null && !game.IsSuspend && game.CurProcess==GameMgr.GameProcess.Play &&
                    Time.timeScale>0f && !blocked) next=Battle;
            else next=Browse;
            if(next==route && System.Object.ReferenceEquals(popup,nextPopup) && scene==nextScene &&
                System.Object.ReferenceEquals(section,nextSection) && overlay==blocked) return;
            route=next;scene=nextScene;popup=nextPopup;section=nextSection;overlay=blocked;
            // Also flush held keys across two consecutive popups of the same type.
            context[0].i=(++sequence<<4)|next;
            AndroidJNI.CallStaticVoidMethod(bridge.GetRawClass(),change,context);
        }
        static bool Take(int bit)
        {
            if((Sample()&bit)==0 || usedFrame==frame || Input.touchCount!=0) return false;
            usedFrame=frame;
            return true;
        }
        public static bool CampBack(bool original,CampMgr current)
        {
            camp=current;
            if(original) return true;
            Sample();
            if(route!=Browse || overlay || PopupMgr.curPopup!=null || section!=current.CurSection) return false;
            bool gift=section is LeteGiftSection || section is LoginEvent;
            return Take(gift ? Circle|Cross : Circle);
        }
        public static bool BackKey()
        {
            if(Input.GetKeyUp(KeyCode.Escape)) return true;
            Sample();
            return route==Browse && overlay && Take(Circle);
        }
        static bool PopupKey(KeyCode key,Popup view)
        {
            Sample();
            if(route!=Dialog || popup==null || view!=popup || view!=PopupMgr.curPopup ||
               view.Control==null || !view.Control.IsVisible || !view.Control.IsEnabled) return false;
            if(key==KeyCode.JoystickButton0) return Take(view.PopupType==PopupType.ONE ? Cross|Circle : Cross);
            if(key==KeyCode.JoystickButton1) return Take(Circle);
            if(key==KeyCode.JoystickButton2) return Take(Square);
            return false;
        }
        public static bool PopupUp(KeyCode key,Popup view)
        {
            return Input.GetKeyUp(key) || PopupKey(key,view);
        }
        public static bool PopupDown(KeyCode key,Popup view)
        {
            return Input.GetKeyDown(key) || PopupKey(key,view);
        }
        static bool unavailable;
        static readonly jvalue[] noArgs=new jvalue[0];

        // Old Unity draws A/B/X/Y even for a PlayStation controller. Match hints to
        // the actual commands and leave the native touch controls in place.
        static readonly System.Collections.Generic.Dictionary<string,Texture2D> glyphs =
            new System.Collections.Generic.Dictionary<string,Texture2D>();
        static readonly System.Collections.Generic.List<dfTextureSprite> hints =
            new System.Collections.Generic.List<dfTextureSprite>();
        static bool paired;
        static float Distance(float x,float y,float a,float b,float c,float d)
        {
            float dx=c-a,dy=d-b;
            float u=Mathf.Clamp01(((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy));
            return Mathf.Sqrt((x-a-u*dx)*(x-a-u*dx)+(y-b-u*dy)*(y-b-u*dy));
        }
        static bool Stroke(string icon,float x,float y,float r)
        {
            if(icon=="square")return Mathf.Abs(Mathf.Max(Mathf.Abs(x),Mathf.Abs(y))-12)<2.2f;
            if(icon=="triangle")return Distance(x,y,0,16,-16,-11)<2.3f ||
                Distance(x,y,0,16,16,-11)<2.3f || Distance(x,y,-16,-11,16,-11)<2.3f;
            if(icon=="circle")return Mathf.Abs(r-14)<2.35f;
            if(icon=="cross")return Distance(x,y,-11,-11,11,11)<2.6f || Distance(x,y,-11,11,11,-11)<2.6f;
            if(icon=="up")return Distance(x,y,0,14,-12,2)<2.4f || Distance(x,y,0,14,12,2)<2.4f ||
                Distance(x,y,0,13,0,-15)<2.7f;
            if(Distance(x,y,-16,-11,-16,11)<2.0f)return true;
            if(icon=="L1") {
                if(Distance(x,y,-16,-11,-3,-11)<2.0f)return true;
            } else if(Distance(x,y,-16,11,-6,11)<2.0f || Distance(x,y,-16,0,-6,0)<2.0f ||
                 Distance(x,y,-4,10,-4,1)<2.0f || Distance(x,y,-11,0,-3,-11)<2.0f)return true;
            if(icon=="R3")return Distance(x,y,15,-11,15,11)<2.0f || Distance(x,y,4,11,15,11)<2.0f ||
                Distance(x,y,5,0,15,0)<2.0f || Distance(x,y,4,-11,15,-11)<2.0f;
            return Distance(x,y,11,11,11,-11)<2.1f || Distance(x,y,5,6,11,11)<2.0f ||
                Distance(x,y,5,-11,17,-11)<2.0f;
        }
        static Texture2D Glyph(string icon)
        {
            Texture2D tex;
            if(glyphs.TryGetValue(icon,out tex) && tex!=null) return tex;
            tex=new Texture2D(64,64,TextureFormat.RGBA32,true);
            tex.name="Button "+icon;
            tex.wrapMode=TextureWrapMode.Clamp;
            Color32[] pixels=new Color32[64*64];
            for(int i=0;i<pixels.Length;i++){
                float x=i%64-31.5f,y=i/64-31.5f,r=Mathf.Sqrt(x*x+y*y);
                pixels[i]=r>31?new Color32(0,0,0,0):r>28?new Color32(8,6,3,255):
                    r>25?new Color32(203,170,126,255):
                    Stroke(icon,x,y,r)?new Color32(255,249,226,255):new Color32(23,18,14,238);
            }
            tex.SetPixels32(pixels);tex.Apply(true,true);
            glyphs[icon]=tex;
            return tex;
        }
        public static void Hint(VirtualInput input)
        {
            var parent=input.GetComponent<dfControl>();
            if(parent==null || parent.Controls.Count==0) return;
            var old=parent.Controls[0];
            string icon=null;
            if(input is VirtualTrigger) icon="cross";
            else if(input is VirtualTargeting) icon="R3";
            else if(input is VirtualItem) icon="up";
            else if(input is VirtualSkill) icon="R1";
            else if(input is VirtualGuard) icon="L1";
            else if(input is VirtualAttack) {
                var cmd=((VirtualAttack)input).command;
                if(cmd==Command.Guard) icon="L1";
                else if(cmd==Command.Attack1) icon="square";
                else if(cmd==Command.Attack2) icon="triangle";
                else if(cmd==Command.Evade) icon="circle";
                else if(cmd==Command.Skill1) icon="R1";
            }
            if(icon==null || old==null) return;
            var marker=parent.AddControl<dfTextureSprite>();
            marker.name="PadHint";
            marker.IsInteractive=false;
            marker.Texture=Glyph(icon);
            float width=Mathf.Max(36f,old.Width*1.18f);
            marker.Size=new Vector2(width,width);
            marker.RelativePosition=old.RelativePosition+new Vector3((old.Width-width)*.5f,(old.Height-width)*.5f,0f);
            old.IsVisible=false;
            marker.IsVisible=paired;
            for(int i=hints.Count-1;i>=0;i--) if(hints[i]==null) hints.RemoveAt(i);
            hints.Add(marker);
        }
        static void ShowHints(bool on)
        {
            if(paired==on)return;
            paired=on;
            for(int i=hints.Count-1;i>=0;i--) {
                if(hints[i]==null) hints.RemoveAt(i);
                else hints[i].IsVisible=on;
            }
        }

        static int Sample()
        {
            if(unavailable) return 0;
            if(frame==Time.frameCount) return state;
            frame=Time.frameCount;
            try {
                if(bridge==null) {
                    bridge=new AndroidJavaClass("dev.armbat.IrePad");
                    read=AndroidJNI.GetStaticMethodID(bridge.GetRawClass(),"read","()I");
                    change=AndroidJNI.GetStaticMethodID(bridge.GetRawClass(),"context","(I)V");
                    if(change==IntPtr.Zero || read==IntPtr.Zero) throw new Exception("Missing gamepad input method");
                }
                SetRoute();
                int bits=AndroidJNI.CallStaticIntMethod(bridge.GetRawClass(),read,noArgs);
                state=bits & 0x0fffffff;
                ShowHints((bits & (1<<28))!=0);
                return state;
            } catch(Exception e) {
                unavailable=true;
                Debug.LogWarning("Gamepad unavailable: "+e.Message);
                return 0;
            }
        }
        public static void Ready(UpdateGUI view)
        {
            if(view!=null && view.tabContinue!=null) view.StartCoroutine(Continue(view));
        }
        static IEnumerator Continue(UpdateGUI view)
        {
            Sample(); // Discard keys pressed during loading.
            yield return null;
            while(view!=null && view.tabContinue!=null && view.tabContinue.IsVisible &&
                  SceneMgr.Instance!=null && SceneMgr.Instance.CurScene!=null &&
                  SceneMgr.Instance.CurScene.scene==SCENE_ID.Scene_Update) {
                if((Sample() & (Cross|Options))!=0 && Input.touchCount==0 && PopupMgr.curPopup==null) {
                    view.TabToContinue();
                    yield break;
                }
                yield return null;
            }
        }
        public static void Menu(PlayerHUD hud)
        {
            Gamepad.hud=hud;
            int mask=hud.menu!=null && hud.menu.IsVisible ? Options|Circle : Options;
            if((Sample() & mask)==0 || hud.menu==null || PopupMgr.curPopup!=null ||
                menuFrame==Time.frameCount || Input.touchCount!=0) return;
            if((route!=Battle && route!=Paused) || usedFrame==frame) return;
            menuFrame=usedFrame=Time.frameCount;
            if(hud.menu.IsVisible) hud.CloseMenu();
            else hud.OpenMenu();
        }
        static VirtualPadBinding owner;
        static bool targeting, active;
        public static bool Play(VirtualPadBinding pad,GameMgr gm,PlayerController player,Command touch,bool stance)
        {
            game=gm;
            int value=Sample();
            if(route!=Battle || usedFrame==frame) value=0;
            if(owner!=pad || (value & Reset)!=0 || gm==null || gm.IsSuspend ||
               (value & Options)!=0 || PopupMgr.curPopup!=null || Input.touchCount!=0 || touch!=Command.None) {
                if(targeting && owner!=null) owner.CancelInvoke("ReleaseTarget");
                owner=pad;
                targeting=false;
                active=false;
            }
            if(route!=Battle || usedFrame==frame || unavailable || player==null || gm==null || gm.IsSuspend || Time.timeScale<=0f ||
               (value & Options)!=0 || PopupMgr.curPopup!=null || Input.touchCount!=0 || touch!=Command.None)
                return false;

            bool previous=active;
            active=(value & ~Reset)!=0;
            if(!active && !previous && !targeting) return false;
            Vector2 vec=new Vector2((sbyte)(value>>12)/127f,(sbyte)(value>>20)/127f);
            if(vec.sqrMagnitude>1f) vec.Normalize();
            Command cmd=vec==Vector2.zero ? Command.None : Command.Run;
            if((value & L1)!=0 || (!stance && (value & GuardHeld)!=0)) cmd=Command.Guard;
            else if((value & Circle)!=0) cmd=Command.Evade;
            else if((value & Square)!=0) cmd=Command.Attack1;
            else if((value & Triangle)!=0) cmd=Command.Attack2;
            else if((value & R1)!=0) cmd=Command.Skill1;
            else if((value & Potion)!=0 && pad.IsUsePortion()) cmd=Command.UsePortion;
            else if((value & Cross)!=0) pad.OnTriggerHit();
            if((value & R3)!=0) { pad.StartTargetTime(); targeting=true; }
            if(targeting && (value & TargetHeld)==0) { pad.SetTarget(); targeting=false; }
            player.SetCommand(vec,cmd,true);
            return true;
        }
    }
}
