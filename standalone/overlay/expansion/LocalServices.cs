// Offline services for the standalone Unity player. All transport endpoints are
// private to this application. There is no dependency on a store, web view, or identity SDK.
using System;
using System.Collections;
using UnityEngine;
using BMNet;
using System.Reflection;

namespace Ire
{
    public static class LocalServices
    {
        static string LocalAddress()
        {
            using (var app = new AndroidJavaClass("local.ire.IreApp"))
            {
                string value = app.CallStatic<string>("baseURL");
                if (value == null || !value.StartsWith("http://127.0.0.1:18749/", StringComparison.Ordinal))
                    return "";
                return value;
            }
        }
        internal static string Region;
        internal const string Allowance = "$40 daily, unused credit carries over";
        const string ProfileKey = "ire.local.profile";

        // Called only from the original Unity main-thread cleanup sites.
        // Leave automatic collection and every native resource release intact.
        // A scene change can dispose several models and unload two resource
        // lists in a burst. One forced collection is sufficient for the burst.
        static float lastCollection = -10f;
        public static void CollectAfterUnload()
        {
            float now = Time.realtimeSinceStartup;
            if (now >= lastCollection && now - lastCollection < 5f) return;
            lastCollection = now;
            GC.Collect();
        }

        public static void CollectAfterDespawn()
        {
            // Replacing one model should never force a heap scan mid-fight.
            var game = Attire.CurrentGame;
            if (game != null && game.CurProcess == GameMgr.GameProcess.Play) return;
            CollectAfterUnload();
        }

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
            string root = "";
            while (true)
            {
                root = LocalAddress();
                if (root.Length > 0 && WebController.Instance != null && SceneMgr.Instance != null)
                {
                    using (var check = new WWW(root + "/service/serviceCheck"))
                    {
                        yield return check;
                        if (String.IsNullOrEmpty(check.error) && check.text.Trim() == "0")
                            break;
                    }
                }
                if (attempts++ == 0)
                {
                    Debug.LogWarning("Opening your offline save.");
                    if (view.permission != null)
                    {
                        view.permissionTitle.Text = "Opening your offline save";
                        view.callTitle.Text = "Solo play";
                        view.callContents.Text = "Please keep ire_slop open while your game loads.";
                        view.storageTitle.Text = view.storageContents.Text = "";
                        view.permissionConfirm.IsVisible = false;
                        view.permission.IsVisible = true;
                    }
                }
                yield return new WaitForSeconds(2f);
            }
            if (view.permission != null) view.permission.IsVisible = false;
            Region = root + "/patch/";
            WebController.Instance.SetServer(Region);
            SceneMgr.Instance.LoadScene(SCENE_ID.Scene_Update, true);
        }

        static float pendingUntil;
        static string Digest(System.Security.Cryptography.HashAlgorithm hash, string value)
        {
            var raw = hash.ComputeHash(System.Text.Encoding.UTF8.GetBytes(value));
            return BitConverter.ToString(raw).Replace("-", "").ToLowerInvariant();
        }

        public static bool SubmitLocal(ChatUI view, string text)
        {
            if (String.IsNullOrEmpty(text) || text.Length > 256) return false;
            string proof;
            using (var hash = new System.Security.Cryptography.SHA256Managed())
            {
                proof = Digest(hash, "ire/offline/input/1/" + text.Trim().ToLowerInvariant());
                string check = Digest(hash, "ire/offline/verify/1/" + proof);
                if (check != "e3340d011017a1499ded50613592747731d38866bb4d4036bef57004466279b3" &&
                    check != "649559f85aa09a5f8634dfc573aced35a4917d9d6f5ec7ab47b1999b23615885" &&
                    check != "e32c6e0de8c6a429c2acb4cd1e25e60e159030c3100f43b9553ed4e8340f403c" &&
                    check != "e289f392d4fffe5d97f7ce51b5d8b39eeb05e4288445034507280491003663b8" &&
                    check != "4619a7e34a26b45901c826df989587d4f3b0b20d57873053bc0da22f21172e26" &&
                    check != "f6d034bf3d55825980a66a6c0a964cf7ef13f463c628160c715d09daad2e7045" &&
                    check != "1a97cd934ba8775e81a820084348e87ba2bb420c8e0b5f85ad237ef5a474bcd4" &&
                    check != "912118c7cd7e1dee76b37d5a7e8e7bcc14a9b0878e283edd0869b1c89aa8c1b8" &&
                    check != "94955a725158bca9f12011ef2ed4f7d85cae16b211298b0286d998eeeefb8eab" &&
                    check != "7162362bf92650933d7d64112f11ff7b51f3006f2490fed99db9eabb407633ba") return false;
            }
            // Consume locally before the chat filter, history and network channel.
            view.input.Text = String.Empty;
            view.Clear();
            if (Time.realtimeSinceStartup < pendingUntil) return true;
            var web = WebController.Instance;
            if (web != null && web.character_sn > 0 && !String.IsNullOrEmpty(Region))
            {
                pendingUntil = Time.realtimeSinceStartup + 13f;
                web.StartCoroutine(LocalDelivery(web, web.character_sn, proof));
            }
            return true;
        }

        static void DeliveryNotice(string message)
        {
            if (CampMgr.Instance != null) CampMgr.Instance.AddToast(message);
            else if (PlayerHUD.Instance != null) PlayerHUD.Instance.AddToast(message);
        }

        static IEnumerator LocalDelivery(WebController web, long character, string proof)
        {
            string request = "{\"pid\":91548,\"packet\":{\"profile\":\"" + Profile()
                + "\",\"character\":" + character + ",\"proof\":\"" + proof + "\"}}";
            string result = "";
            using (var w = new WWW(Region, System.Text.Encoding.UTF8.GetBytes(request)))
            {
                float until = Time.realtimeSinceStartup + 12f;
                while (!w.isDone && Time.realtimeSinceStartup < until) yield return null;
                if (w.isDone && String.IsNullOrEmpty(w.error)) result = w.text.Trim();
            }
            pendingUntil = 0f;
            if (web == null || web.character_sn != character) yield break;
            if (result.StartsWith("8|") || result.StartsWith("10|"))
            {
                string[] values = result.Split('|');
                int gems, gold;
                if (values.Length != 4 || (values[1] != "1" && values[1] != "0") ||
                    !Int32.TryParse(values[2], out gems) || gems < 0 ||
                    !Int32.TryParse(values[3], out gold) || gold < 0)
                {
                    DeliveryNotice("Check your inventory and balance.");
                    yield break;
                }
                Player.Instance.Gem = gems;
                Player.Instance.Gold = gold;
                if (CampMgr.Instance != null) CampMgr.Instance.SetPlayerData();
                web.GetInventory(delegate(object unused) {
                    if (web != null && web.character_sn == character)
                        DeliveryNotice(values[1] == "0" ? "Already claimed." :
                            values[0] == "10" ? "+5,000 gems, $600 shop credit and 4 S+ Rift boxes." :
                            "+3,000 gems, 1,000,000 gold and 22 boxes.");
                });
            }
            else if (result == "9") DeliveryNotice("Spend some gold or gems first, then try again.");
            else if (result.StartsWith("6|"))
            {
                string[] amounts = result.Split('|');
                int total;
                if (amounts.Length == 3 && (amounts[1] == "8000" || amounts[1] == "0") &&
                    Int32.TryParse(amounts[2], out total) && total >= 0)
                {
                    Player.Instance.Gem = total;
                    if (CampMgr.Instance != null) CampMgr.Instance.SetPlayerData();
                    DeliveryNotice(amounts[1] == "0" ? "Already claimed." : "+8,000 gems.");
                }
                else DeliveryNotice("Check your gem balance.");
            }
            else if (result.StartsWith("4|"))
            {
                string[] amounts = result.Split('|');
                if (amounts.Length == 3)
                    DeliveryNotice("+" + amounts[1] + " shop credit. Balance " + amounts[2]);
                else DeliveryNotice("Check your virtual shop balance.");
            }
            else if (result == "13" || result == "12" || result == "1" || result == "7" || result == "2" || result.StartsWith("5|") || result.StartsWith("11|"))
            {
                string notice = result == "2" ? "Already claimed." : "Rewards added to inventory.";
                if (result == "13") notice = "6 S+ Broken Swords and 6 S+ Broken Helms added.";
                if (result == "12") notice = "Relic V x2, Feronia's Shred x500, Splinter x50.";
                if (result == "7") notice = "Amber delivered. C x999, B x700, A x500, S x200.";
                if (result.StartsWith("5|") || result.StartsWith("11|"))
                {
                    string[] amounts = result.Split('|');
                    if (amounts.Length == 3)
                        notice = (amounts[0] == "11" ? "2 Relic VI, 10 S+ shard boxes. +" : "Boxes added. +")
                            + amounts[1] + " shop credit.";
                }
                web.GetInventory(delegate(object unused) {
                    if (web != null && web.character_sn == character)
                        DeliveryNotice(notice);
                });
            }
            else if (result == "3") DeliveryNotice("Make room in your inventory and try again.");
            else DeliveryNotice("Could not confirm delivery. Please try again.");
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
            LastCampaign.BeginLogin();
            var words = SystemDataMgr.Instance.LocalizeMgr;
            var prompt = words.Find("GOOGLEGUESTPAYINGWARNING");
            if (prompt != null)
            {
                prompt.Name = "Local reward";
                prompt.Contents = "Use your virtual shop allowance? " + Allowance + ". No real money is charged.";
            }
            // Updates may reuse the previous edition's cached localization bundle.
            var billing = words.Find("BILLING_ERROR");
            if (billing != null)
            {
                billing.Name = "Virtual shop";
                billing.Contents = Allowance + ". Check your balance in the shop.";
            }
            // Use one locally generated profile for this installation.
            var web = WebController.Instance;
            var client = (BmWebClient)typeof(WebController).GetField("bmWebClient",
                BindingFlags.NonPublic | BindingFlags.Instance).GetValue(web);
            var guest = new Req_Login {
                device_type = 2, android_uid = Profile(),
                sns_sn = "", sns_type = 0, sns_user_name = "", jailbreak = false
            };
            web.StartCoroutine(client.Send_AndWait<Req_Login>(guest,callback,0));
        }

        public static void Camp(CampMgr camp)
        {
            LastCampaign.LoadGates(camp);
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
            int id = ++shopRevision;
            shop.StartCoroutine(AllowanceLoop(shop, id));
        }

        static int shopRevision, refreshed;
        static string balance = Allowance;
        public static void Bought(Shop shop) { refreshed++; }
        public static string ConfirmPrice(string description, SDataPremiumShop offer)
        {
            if (ShopPrice("", offer).Length == 0) return description;
            // The eighth reward in Level-up XI pushes Mileage below the
            // confirmation panel. Keep the amount and remove its blank spacer.
            if (offer.Index == 128112 && description != null)
                description = description.Replace("\n\n", "\n");
            return balance + "\n" + description;
        }

        // Reuse the authenticated, read-only journal. The service alone
        // decides what can be bought, including at the next daily credit.
        static IEnumerator AllowanceLoop(Shop shop, int id)
        {
            string packet = "{\"pid\":91542,\"packet\":{\"profile\":\"" + Profile() + "\"}}";
            while (id == shopRevision && shop != null && CampMgr.Instance.CurSection == shop)
            {
                int seen = refreshed;
                using (var w = new WWW(Region, System.Text.Encoding.UTF8.GetBytes(packet)))
                {
                    float end = Time.realtimeSinceStartup + 8f;
                    while (!w.isDone && Time.realtimeSinceStartup < end) yield return null;
                    if (id != shopRevision || shop == null || CampMgr.Instance.CurSection != shop) yield break;
                    string[] fields = w.isDone && String.IsNullOrEmpty(w.error) ? w.text.Split('|') : null;
                    balance = fields != null && fields.Length == 5 && fields[0] == "41" ? fields[2] : Allowance;
                    if (shop.mileageTimer != null) shop.mileageTimer.Text = balance;
                    var words = SystemDataMgr.Instance.LocalizeMgr;
                    var err = words.Find("BILLING_ERROR");
                    if (err != null) err.Contents = "Shop credit " + Allowance + ". " + balance;
                    var prompt = words.Find("GOOGLEGUESTPAYINGWARNING");
                    if (prompt != null) prompt.Contents = balance + ". No real money is charged.";
                }
                float again = Time.realtimeSinceStartup + 15f;
                while (seen == refreshed && Time.realtimeSinceStartup < again && id == shopRevision &&
                       shop != null && CampMgr.Instance.CurSection == shop) yield return null;
            }
        }

        // Former Pay offers retain their zero-gem transport rows. Only replace
        // the displayed price when the matching offer has a virtual USD heading.
        public static string ShopPrice(string original, SDataPremiumShop item)
        {
            if (item == null || item.BuyPrice != 0 || item.EventBuyPrice != 0)
                return original;
            var label = SystemDataMgr.Instance.LocalizeMgr.Find(item.Index.ToString());
            string text = label == null ? null : label.Contents;
            const string prefix = "Virtual $";
            if (text == null || !text.StartsWith(prefix, StringComparison.Ordinal))
                return original;
            int end = text.IndexOf(" · ", prefix.Length, StringComparison.Ordinal);
            if (end <= prefix.Length) return original;
            return text.Substring(prefix.Length - 1, end - prefix.Length + 1);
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

        public static void Events()
        {
            Journey.OpenEvents();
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
