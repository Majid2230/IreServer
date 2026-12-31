using System;
using System.Collections;
using BMNet;
using UnityEngine;

namespace Ire
{
    // Only a live, player-controlled Echo session can arm a repeat. The
    // service creates the next room. All combat and loot stay on the normal path.
    public sealed class RiftRepeat : MonoBehaviour
    {
        [Serializable] public sealed class Reply
        {
            public int error_code, offering, price, available;
            public string token;
            public ItemData item;
            public Res_CreateCrack room;
        }

        CrackSuccess popup;
        GameMgr arena;
        Res_CreateCrack source;
        long character;
        string previous, message;
        float remaining;
        bool stopped, paused, waiting;
        Reply reply;
        GUIStyle label, button;
        static GameMgr destination;
        static Res_CreateCrack original, next;

        internal static bool Live(GameMgr game)
        {
            return game != null && game.Auto_Play && GameMgr.game_data != null &&
                GameMgr.game_data.eco && GameMgr.response is Res_CreateCrack &&
                !String.IsNullOrEmpty(RiftAttempt.Token());
        }

        public static void Results(CrackSuccess screen)
        {
            GameMgr game = Util.GetGameManager();
            if (!Live(game) || screen.GetComponent<RiftRepeat>() != null) return;
            var run = screen.gameObject.AddComponent<RiftRepeat>();
            run.popup = screen;
            run.arena = game;
            run.source = (Res_CreateCrack)GameMgr.response;
            run.previous = RiftAttempt.Token();
            run.character = WebController.Instance.character_sn;
            run.StartCoroutine(run.Countdown());
        }

        bool Current()
        {
            return !stopped && popup != null && popup.Control != null && arena != null &&
                GameMgr.response == source && WebController.Instance != null &&
                character == WebController.Instance.character_sn;
        }

        bool Ready()
        {
            return Current() && PopupMgr.curPopup == popup && popup.Control.IsInteractive &&
                popup.Control.IsVisible && Live(arena);
        }

        void OnApplicationPause(bool value) { paused = value; }

        IEnumerator Fetch(string id)
        {
            string extra = id == null ? "" : ",\"ire_attempt\":\"" + id + "\"";
            string body = "{\"pid\":91552,\"packet\":{\"profile\":\"" + LocalServices.Profile() +
                "\",\"character\":" + character + ",\"index\":" + source.crack_index +
                ",\"previous\":\"" + previous + "\"" + extra + "}}";
            reply = null;
            float start = Time.realtimeSinceStartup;
            using(var web = new WWW(LocalServices.Region, System.Text.Encoding.UTF8.GetBytes(body))){
                while(!web.isDone && Time.realtimeSinceStartup-start < 12f) yield return null;
                if(web.isDone && String.IsNullOrEmpty(web.error)){
                    try { reply = JsonHelper.Deserialize<Reply>(web.text); }
                    catch(Exception e) { Debug.LogWarning("Rift repeat reply: " + e.Message); }
                }
            }
        }

        string Reason()
        {
            if(reply != null){
                if(reply.error_code == 954) return reply.offering == 96200 ? "Not enough Rift Shards" : "No Rift keys left";
                if(reply.error_code == 901) return "Echo Auto Play expired";
                if(reply.error_code == 902) return "Inventory full";
            }
            return "Rift repeat stopped";
        }

        IEnumerator Countdown()
        {
            while(Current() && !popup.Control.IsInteractive) yield return null;
            if(!Ready()) yield break;
            yield return StartCoroutine(Fetch(null));
            if(!Ready()) yield break;
            if(reply != null && reply.error_code == 0 && reply.price > 0 && reply.available >= reply.price){
                string unit = reply.offering == 96200 ? "Rift Shards" : "Rift key";
                remaining = 5f;
                string cost = "  |  " + reply.price + " " + unit + "  (" + reply.available + " left)";
                while(remaining > 0){
                    if(!Ready()) yield break;
                    message = "Auto Play in " + Mathf.CeilToInt(remaining) + "s" + cost;
                    yield return null;
                    if(!paused && Input.touchCount == 0 && !Input.GetMouseButton(0))
                        remaining -= Mathf.Min(.1f, Time.unscaledDeltaTime);
                }
                if(!Ready() || paused) yield break;
                // No user input can race a paid start after the countdown.
                waiting = true;
                message = "Opening Rift...";
                popup.Control.IsInteractive = false;
                string tag = Guid.NewGuid().ToString("N");
                yield return StartCoroutine(Fetch(tag));
                if(!Current()) yield break;
                popup.Control.IsInteractive = true;
                if(reply != null && reply.error_code == 0 && reply.token == tag &&
                   reply.room != null && reply.room.crack_index == source.crack_index &&
                   reply.room.crack_level == source.crack_level && reply.item != null){
                    Player.Instance.InvenMgr.SetItem(reply.item);
                    original = source;
                    next = RiftAttempt.Bind(reply.room,tag);
                    destination = arena;
                    Close();
                    yield break;
                }
            }
            waiting = true;
            message = Reason() + "  |  Returning to Rifts";
            float end = Time.realtimeSinceStartup + 2f;
            while(Ready() && Time.realtimeSinceStartup < end) yield return null;
            if(Ready()) Close();
        }

        void Close()
        {
            stopped = true;
            message = null;
            popup.OnCancel();
        }

        // Called after native GameMgr.ExitQuest has released the old fight.
        public static bool TryLoad(GameMgr game)
        {
            if(next == null || game != destination) return false;
            Res_CreateCrack room = next;
            bool valid = GameCore.IsInitialized && GameMgr.response == original;
            next = original = null;
            destination = null;
            if(!valid) return false;
            var quest = SystemDataMgr.Instance.QuestMgr.Find(room.crack_index, room.crack_level);
            if(quest == null) return false;
            Player.Instance.Buff = room.character_buff;
            GameMgr.response = room;
            GameMgr.QuestData = quest;
            SceneMgr.Instance.LoadScene(SCENE_ID.Scene_Game, room.crack_index.ToString());
            return true;
        }

        void OnGUI()
        {
            if(String.IsNullOrEmpty(message) || !Current() || PopupMgr.curPopup != popup ||
               (!waiting && !Ready())) return;
            float s = Mathf.Min(Screen.width/960f, Screen.height/540f);
            float w = 550f*s, h = 51f*s, x = (Screen.width-w)*.5f, y = Screen.height-64f*s;
            if(label == null){
                label = new GUIStyle(GUI.skin.label);
                label.alignment = TextAnchor.MiddleCenter;
                label.normal.textColor = new Color(1f,.86f,.57f);
                button = new GUIStyle(GUI.skin.button);
                button.fontStyle = FontStyle.Bold;
            }
            label.fontSize = button.fontSize = Mathf.RoundToInt(19*s);
            Color saved = GUI.color;
            int depth = GUI.depth;
            GUI.depth = -5500;
            GUI.color = new Color(.075f,.055f,.05f,.97f);
            GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture);
            GUI.color = Color.white;
            GUI.Label(new Rect(x,y,waiting ? w : w-111*s,h),message,label);
            if(!waiting && GUI.Button(new Rect(x+w-112*s,y+3*s,108*s,h-6*s),"Stop",button)) Close();
            GUI.depth = depth;
            GUI.color = saved;
        }
    }
}
