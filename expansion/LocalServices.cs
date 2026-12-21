// Offline services for the standalone Unity player. All transport endpoints are
// emulator-local. There is no dependency on a store, web view, or identity SDK.
using System;
using System.Collections;
using UnityEngine;
using BMNet;
using System.Reflection;

namespace Ire
{
    public static class LocalServices
    {
        const string Endpoint = "http://10.0.2.2:8080/patch/";
        internal static string Region;
        const string ProfileKey = "ire.local.profile";

        public static void Activate(GameCore core)
        {
            ResourcesMgr.version = core.bundleversion.Replace(".", "");
            Application.targetFrameRate = 60;
            Screen.sleepTimeout = -1;
            UnityEngine.Object.DontDestroyOnLoad(core);
            Application.runInBackground = true;
            Caching.maximumAvailableDiskSpace = 100000000L;
        }

        // The player already mounted its own game data. Init reads game
        // preferences and binds the font from the locally supplied resources.
        public static void StartPlayer(InitGUI view)
        {
            if (view.permission != null) view.permission.IsVisible = false;
            var core = UnityEngine.Object.FindObjectOfType<GameCore>();
            Debug.Log("[Solo] Loading player data " + Application.dataPath);
            core.Init();
            string language;
            SaveDataMgr.LoadApplicationData<string>("?tag=LANGUAGE", out language);
            var font = ResourcesMgr.LoadResource("UI/Font/Font_" + language) as GameObject;
            if (font != null) GameCore.Font = font.GetComponent<dfDynamicFont>();
            Debug.Log("[Solo] Starting player.");
            view.StartCoroutine(Connect(view));
        }

        static IEnumerator Connect(InitGUI view)
        {
            // Start order across components is unspecified. The controller
            // creates its packet client in Start rather than Awake.
            yield return null;
            int attempts = 0;
            while (true)
            {
                if (WebController.Instance != null && SceneMgr.Instance != null)
                {
                    using (var check = new WWW("http://10.0.2.2/service/serviceCheck"))
                    {
                        float deadline = Time.realtimeSinceStartup + 10f;
                        while (!check.isDone && Time.realtimeSinceStartup < deadline) yield return null;
                        if (check.isDone && String.IsNullOrEmpty(check.error) && check.text.Trim() == "0")
                            break;
                    }
                }
                if (attempts++ == 0)
                {
                    Debug.LogWarning("Waiting for the local game server.");
                    if (view.permission != null)
                    {
                        view.permissionTitle.Text = "Waiting for the local game server";
                        view.callTitle.Text = "Solo play";
                        view.callContents.Text = "Keep the local server running. The game will reconnect automatically.";
                        view.storageTitle.Text = view.storageContents.Text = "";
                        view.permissionConfirm.IsVisible = false;
                        view.permission.IsVisible = true;
                    }
                }
                float retryAt = Time.realtimeSinceStartup + Mathf.Min(8f, 2f * Mathf.Max(1, attempts));
                while (Time.realtimeSinceStartup < retryAt) yield return null;
            }
            if (view.permission != null) view.permission.IsVisible = false;
            Region = Endpoint;
            WebController.Instance.SetServer(Region);
            SceneMgr.Instance.LoadScene(SCENE_ID.Scene_Update, true);
        }

        public static string Profile()
        {
            string id = PlayerPrefs.GetString(ProfileKey, "");
            if (id.Length == 0)
            {
                id = Guid.NewGuid().ToString("N");
                PlayerPrefs.SetString(ProfileKey, id);
                PlayerPrefs.Save();
            }
            return id;
        }

        public static void Login(Action<object> callback)
        {
            var words = SystemDataMgr.Instance.LocalizeMgr;
            var prompt = words.Find("GOOGLEGUESTPAYINGWARNING");
            if (prompt != null)
            {
                prompt.Name = "Local reward";
                prompt.Contents = "Claim this reward for free on your solo save? Purchase limits still apply.";
            }
            // This private Android-x86 guest is a developer image. Identify
            // it accordingly to our local server, with no social identity.
            var web = WebController.Instance;
            var client = (BmWebClient)typeof(WebController).GetField("bmWebClient",
                BindingFlags.NonPublic | BindingFlags.Instance).GetValue(web);
            var guest = new Req_Login {
                device_type = 2, android_uid = Profile(),
                sns_sn = "", sns_type = 0, sns_user_name = "", jailbreak = true
            };
            web.StartCoroutine(client.Send_AndWait<Req_Login>(guest,callback,0));
        }

        public static void Camp(CampMgr camp)
        {
            if (camp.guest_warning != null) camp.guest_warning.IsVisible = false;
            if (camp.sns != null) camp.sns.IsVisible = false;
        }

        public static void LocalShop(InAppPurchaseMgr shop)
        {
            shop.SetReady();
            SystemDataMgr.Instance.PremiumMgr.Clear();
        }

        public static void ShopPanel(Shop shop)
        {
            shop.paymentButton.IsVisible = false;
            shop.paymentPanel.IsVisible = false;
        }

        // Local and currency items share a server transaction, including the
        // same limits, trade checks and inventory callbacks. No receipts.
        public static void Claim(bool confirmed, SDataPremiumShop item, Action<object> callback)
        {
            if (confirmed && item != null)
                WebController.Instance.BuyPremiumItem(item.Index, callback);
        }

        public static void Daily(CampMgr camp)
        {
            if (Player.Instance.CanAdsForGem)
                WebController.Instance.AdsForGem(camp.OnAdsForGem<object>);
            else
                camp.AddToast("All daily rewards have been claimed.");
        }

        public static void Temple(Action<object> callback)
        {
            WebController.Instance.AdsForTemple(callback);
        }

        public static void Guide()
        {
            if (CampMgr.Instance == null) return;
            var popup = PopupMgr.AddPopup(PopupType.ONE, null);
            if (popup != null)
                popup.SetData("Field notes", "Dodge when the enemy commits. Break exposed parts and collect the drops before leaving. Visit the forge to combine matching pieces at maximum rank.");
        }

        public static void ExternalLink(string unused)
        {
            LocalOnly();
        }

        public static void LocalOnly()
        {
            if (CampMgr.Instance != null) CampMgr.Instance.AddToast("Solo play uses your local save.");
        }
    }
}
