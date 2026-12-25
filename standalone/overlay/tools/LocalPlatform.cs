// Link the standalone Unity player to the emulator's local services.
// The build operates in memory on a fresh copy of the supplied gameplay code.
// Leave combat, packet serialization and the save/progression rules unchanged.
using System;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

public static class LocalPlatform
{
    public static void Apply(ModuleDefinition app, ModuleDefinition extension)
    {
        new PlayerBindings(app, extension).Link();
    }

    sealed class PlayerBindings
    {
        readonly ModuleDefinition app;
        readonly TypeDefinition services;
        readonly MethodReference callbackConstructor;

        public PlayerBindings(ModuleDefinition app, ModuleDefinition extension)
        {
            this.app = app;
            services = extension.GetType("Ire.LocalServices");
            // Use the game's own System.Action type. Desktop Mono and the
            // Android player bind System.Action in different runtime profiles.
            callbackConstructor = (MethodReference)Method("UpdateGUI", "Login").Body.Instructions
                .First(i => i.OpCode == OpCodes.Newobj &&
                    ((MethodReference)i.Operand).DeclaringType.FullName == "System.Action`1<System.Object>").Operand;
        }

        MethodDefinition Method(string type, string name)
        {
            return app.GetType("Ire." + type).Methods.Single(m => m.Name == name);
        }

        MethodReference Local(string name)
        {
            return app.ImportReference(services.Methods.Single(m => m.Name == name && m.IsStatic));
        }

        static ILProcessor Begin(MethodDefinition m)
        {
            m.Body = new MethodBody(m);
            return m.Body.GetILProcessor();
        }

        void Bind(string type, string name, string service, bool passSelf = false)
        {
            var m = Method(type, name);
            var fn = Local(service);
            if (fn.Parameters.Count != (passSelf ? 1 : 0) || fn.ReturnType.FullName != m.ReturnType.FullName ||
                (passSelf && (m.IsStatic || fn.Parameters[0].ParameterType.FullName != m.DeclaringType.FullName)))
                throw new InvalidOperationException("Local service signature mismatch at " + m.FullName);
            var il = Begin(m);
            if (passSelf) il.Emit(OpCodes.Ldarg_0);
            il.Emit(OpCodes.Call, fn);
            il.Emit(OpCodes.Ret);
        }

        void LocalInput()
        {
            // Offline profiles can use the input field at any level.
            var limit = Method("ChatUI", "ToggleChat").Body.Instructions.Single(i =>
                i.OpCode.FlowControl == FlowControl.Call && ((MethodReference)i.Operand).Name == "get_Level").Next;
            if ((limit.OpCode != OpCodes.Ldc_I4_S && limit.OpCode != OpCodes.Ldc_I4) ||
                Convert.ToInt32(limit.Operand) != 20) throw new InvalidOperationException("Chat level gate changed");
            limit.OpCode = OpCodes.Ldc_I4_0;
            limit.Operand = null;
            var submit = Method("ChatUI", "OnSubmitText");
            if (submit.Parameters.Count != 2 || submit.Parameters[1].ParameterType.FullName != "System.String")
                throw new InvalidOperationException("Unexpected chat signature");
            var il = submit.Body.GetILProcessor();
            var first = submit.Body.Instructions[0];
            il.InsertBefore(first, il.Create(OpCodes.Ldarg_0));
            il.InsertBefore(first, il.Create(OpCodes.Ldarg_2));
            il.InsertBefore(first, il.Create(OpCodes.Call, Local("SubmitLocal")));
            il.InsertBefore(first, il.Create(OpCodes.Brfalse, first));
            il.InsertBefore(first, il.Create(OpCodes.Ret));
        }

        void Unavailable(string type, params string[] names)
        {
            foreach (var name in names)
            {
                var m = Method(type, name);
                var il = Begin(m);
                switch (m.ReturnType.FullName)
                {
                    case "System.Void": break;
                    case "System.Boolean": il.Emit(OpCodes.Ldc_I4_0); break;
                    default: throw new InvalidOperationException(m.FullName);
                }
                il.Emit(OpCodes.Ret);
            }
        }

        void Callback(string type, string entry, string handler, string service, string itemField = null)
        {
            var m = Method(type, entry);
            var target = new GenericInstanceMethod(Method(type, handler));
            target.GenericArguments.Add(app.TypeSystem.Object);
            var il = Begin(m);
            if (itemField != null)
            {
                il.Emit(OpCodes.Ldarg_1);
                il.Emit(OpCodes.Ldarg_0);
                il.Emit(OpCodes.Ldfld, m.DeclaringType.Fields.Single(f => f.Name == itemField));
            }
            il.Emit(OpCodes.Ldarg_0);
            il.Emit(OpCodes.Ldftn, target);
            il.Emit(OpCodes.Newobj, callbackConstructor);
            il.Emit(OpCodes.Call, Local(service));
            il.Emit(OpCodes.Ret);
        }

        // Decorate only the final text passed to the cost label. The original
        // currency, eligibility, event logic and local transaction stay intact.
        void ShopPrices(MethodDefinition m, bool popup)
        {
            var il = m.Body.GetILProcessor();
            var prices = m.Body.Instructions.Where(i => i.OpCode == OpCodes.Ldfld &&
                ((FieldReference)i.Operand).DeclaringType.FullName == "Ire.SDataPremiumShop" &&
                (((FieldReference)i.Operand).Name == "BuyPrice" ||
                 ((FieldReference)i.Operand).Name == "EventBuyPrice")).ToArray();
            if (prices.Length != (popup ? 4 : 6)) throw new InvalidOperationException(m.FullName);
            foreach (var price in prices)
            {
                var set = price.Next.Next.Next.Next;
                var setter = set.Operand as MethodReference;
                var item = price.Previous;
                if (setter == null || setter.Name != "set_Text" ||
                    setter.DeclaringType.Name != (popup ? "dfButton" : "dfLabel"))
                    throw new InvalidOperationException("Unexpected price label in " + m.FullName);
                if (popup)
                {
                    il.InsertBefore(set, il.Create(OpCodes.Ldarg_0));
                    il.InsertBefore(set, il.Create(OpCodes.Ldfld, (FieldReference)item.Operand));
                }
                else il.InsertBefore(set, il.Create(OpCodes.Ldloc, (VariableDefinition)item.Operand));
                il.InsertBefore(set, il.Create(OpCodes.Call, Local("ShopPrice")));
            }
        }

        void LevelProgress()
        {
            // Keep the game's level calculation and the level-up flag. The
            // original called a marketing SDK at a handful of milestone levels.
            var m = Method("Player", "set_EXP");
            var level = m.DeclaringType.Fields.Single(f => f.Name == "level");
            var raised = m.DeclaringType.Fields.Single(f => f.Name == "levelup");
            var points = m.DeclaringType.Fields.Single(f => f.Name == "exp");
            var rowLevel = app.GetType("Ire.SDataPlayer").Fields.Single(f => f.Name == "Level");
            var il = Begin(m);
            var store = il.Create(OpCodes.Ldarg_0);
            il.Emit(OpCodes.Ldarg_0);
            il.Emit(OpCodes.Ldarg_1);
            il.Emit(OpCodes.Stfld, points);
            m.Body.Variables.Add(new VariableDefinition(level.FieldType));
            il.Emit(OpCodes.Ldarg_0);
            il.Emit(OpCodes.Call, Method("Player", "GetPlayerData"));
            il.Emit(OpCodes.Ldfld, rowLevel);
            il.Emit(OpCodes.Stloc_0);
            il.Emit(OpCodes.Ldloc_0);
            il.Emit(OpCodes.Ldarg_0);
            il.Emit(OpCodes.Ldfld, level);
            il.Emit(OpCodes.Ble, store);
            il.Emit(OpCodes.Ldarg_0);
            il.Emit(OpCodes.Ldc_I4_1);
            il.Emit(OpCodes.Stfld, raised);
            il.Append(store);
            il.Emit(OpCodes.Ldloc_0);
            il.Emit(OpCodes.Stfld, level);
            il.Emit(OpCodes.Ret);
        }

        void SoloNetwork()
        {
            // First login runs the arena ping coroutine even if the arena
            // menu is hidden. Select the game's built-in offline backend.
            var backend = app.GetType("Ire.ArenaNetworkMgr");
            var offline = backend.NestedTypes.Single(t => t.Name == "NetworkType")
                .Fields.Single(f => f.Name == "None");
            foreach (var type in new[] { "CampMgr", "ArenaConnector", "ArenaConnectAndJoinLobby", "NetMatchMgr" })
            {
                var write = Method(type, "Awake").Body.Instructions.Single(i => i.OpCode == OpCodes.Stsfld &&
                    ((FieldReference)i.Operand).DeclaringType == backend && ((FieldReference)i.Operand).Name == "networkType");
                if (write.Previous.OpCode != OpCodes.Ldc_I4_1) throw new InvalidOperationException(type);
                write.Previous.OpCode = OpCodes.Ldc_I4;
                write.Previous.Operand = Convert.ToInt32(offline.Constant);
            }
        }

        void CampUI()
        {
            // Don't enqueue the retired community popup on login. Keep the
            // manual section's transition back to camp, including its fade.
            var cafe = Method("CampMgr","Start").Body.Instructions.Single(i =>
                i.Operand is MethodReference && ((MethodReference)i.Operand).FullName ==
                    "System.Boolean Ire.Player::get_IsViewCafe()");
            if (cafe.Previous.OpCode != OpCodes.Call ||
                ((MethodReference)cafe.Previous.Operand).FullName != "Ire.Player Ire.Player::get_Instance()" ||
                cafe.Next.OpCode != OpCodes.Brtrue)
                throw new InvalidOperationException("Unexpected community startup sequence");
            cafe.Previous.OpCode = OpCodes.Nop;
            cafe.Previous.Operand = null;
            cafe.OpCode = OpCodes.Ldc_I4_1;
            cafe.Operand = null;
            var m = Method("CampMgr", "Awake");
            var il = m.Body.GetILProcessor();
            foreach (var ret in m.Body.Instructions.Where(i => i.OpCode == OpCodes.Ret).ToArray())
            {
                ret.OpCode = OpCodes.Ldarg_0;
                var call = il.Create(OpCodes.Call, Local("Camp"));
                il.InsertAfter(ret, call);
                il.InsertAfter(call, il.Create(OpCodes.Ret));
            }
            // Replace old external links with a local message, preserving
            // cleanup and scene changes in the calling menu actions.
            foreach (var type in new[] { "CampMgr", "Option", "NoticeSection", "UpdateGUI", "WebController" })
            foreach (var fn in app.GetType("Ire." + type).Methods.Where(v => v.HasBody))
            foreach (var op in fn.Body.Instructions)
            {
                var dest = op.Operand as MethodReference;
                if (dest != null && dest.FullName == "System.Void UnityEngine.Application::OpenURL(System.String)")
                    op.Operand = Local("ExternalLink");
            }
        }

        // Preserve the original mutation-safe snapshot whenever any effects are
        // active. With none, jump to the same shadow update as an empty loop.
        void SkipEmptyEffects()
        {
            var method = Method("MoveController", "Update");
            var code = method.Body.Instructions;
            var il = method.Body.GetILProcessor();
            var input = code.Single(i => i.OpCode == OpCodes.Ldfld &&
                ((FieldReference)i.Operand).Name == "holdingAffects");
            var count = code.Single(i => i.OpCode == OpCodes.Callvirt &&
                ((MethodReference)i.Operand).Name == "get_Count");
            var shadow = code.First(i => i.OpCode == OpCodes.Ldfld &&
                ((FieldReference)i.Operand).Name == "decalShadow").Previous;
            if (input.Previous.OpCode != OpCodes.Ldarg_0 || input.Next.OpCode != OpCodes.Newobj ||
                shadow.OpCode != OpCodes.Ldarg_0 || code.IndexOf(shadow) <= code.IndexOf(count) ||
                ((FieldReference)input.Operand).FieldType.FullName !=
                ((MethodReference)count.Operand).DeclaringType.FullName)
                throw new InvalidOperationException("Review actor effect update");
            var copy = input.Next;
            il.InsertBefore(copy, il.Create(OpCodes.Callvirt, (MethodReference)count.Operand));
            il.InsertBefore(copy, il.Create(OpCodes.Brfalse, shadow));
            il.InsertBefore(copy, il.Create(OpCodes.Ldarg_0));
            il.InsertBefore(copy, il.Create(OpCodes.Ldfld, (FieldReference)input.Operand));
        }

        // A finished, empty trail has no points to age or vertices to clear.
        // Keep the end-of-swing frame, fade, and first clear exactly as before.
        void SkipIdleTrails()
        {
            var method = Method("MeleeWeaponTrail", "Update");
            var code = method.Body.Instructions;
            var first = code[0];
            var il = method.Body.GetILProcessor();
            var count = (MethodReference)code.First(i => i.OpCode == OpCodes.Callvirt &&
                ((MethodReference)i.Operand).Name == "get_Count").Operand;
            var vertices = (MethodReference)code.First(i => i.OpCode == OpCodes.Callvirt &&
                ((MethodReference)i.Operand).Name == "get_vertexCount").Operand;
            foreach (var name in new[] {"_emit", "_lastFrameEmit", "_points", "_smoothedPoints", "_trailMesh"})
            {
                var field = method.DeclaringType.Fields.Single(f => f.Name == name);
                il.InsertBefore(first, il.Create(OpCodes.Ldarg_0));
                il.InsertBefore(first, il.Create(OpCodes.Ldfld, field));
                if (name == "_points" || name == "_smoothedPoints")
                {
                    if (count.DeclaringType.FullName != field.FieldType.FullName)
                        throw new InvalidOperationException("Review trail point type");
                    il.InsertBefore(first, il.Create(OpCodes.Callvirt, count));
                }
                if (name == "_trailMesh")
                {
                    il.InsertBefore(first, il.Create(OpCodes.Brfalse, first));
                    il.InsertBefore(first, il.Create(OpCodes.Ldarg_0));
                    il.InsertBefore(first, il.Create(OpCodes.Ldfld, field));
                    il.InsertBefore(first, il.Create(OpCodes.Callvirt, vertices));
                }
                il.InsertBefore(first, il.Create(OpCodes.Brtrue, first));
            }
            il.InsertBefore(first, il.Create(OpCodes.Ret));
        }

        void PaceCleanup(string type, string method, string service)
        {
            var call = Method(type, method).Body.Instructions.Single(i =>
                i.OpCode == OpCodes.Call && i.Operand is MethodReference &&
                ((MethodReference)i.Operand).FullName == "System.Void System.GC::Collect()");
            call.Operand = Local(service);
        }

        public void Link()
        {
            SkipEmptyEffects();
            SkipIdleTrails();
            PaceCleanup("ResourcesMgr", "UnLoadAll", "CollectAfterUnload");
            PaceCleanup("CombineCharacter", "Despawn", "CollectAfterDespawn");
            Bind("GameCore", "Awake", "Activate", true);
            Bind("InitGUI", "Start", "StartPlayer", true);
            Bind("Util", "GetAndroid_UID", "Profile");
            Bind("Util", "GetDevice_UID", "Profile");
            Callback("UpdateGUI", "Login", "OnGameLogin", "Login");
            Callback("LoginGUI", "Start", "OnGameLogin", "Login");

            // Social account and device linking remain unavailable offline.
            // Player achievements still run against the local game server.
            Unavailable("GameCore", "InitSNS", "IsSNSConnected", "TryConnectSNS",
                "InitNaverCafeHome", "HideNaverCafeHome", "MatchNaverCafeID",
                "RegisterGCM", "SendOneSignalTags", "OnApplicationPause",
                "InitAds", "ShowAds", "IsAdsReady", "FacebookInit");
            Unavailable("ChatMgr", "Init", "Connect", "Disconnect", "IsConnected",
                "EnterOpenChannel", "EnterGroupChannel", "QueryChannelList", "LeaveChannel");
            Unavailable("Option", "OnPickerOpen");
            Bind("GameCore", "OpenArticle", "Guide");
            Bind("GameCore", "ShowNaverCafeHome", "Events");
            Bind("CampMgr", "ViewGuide", "Guide");
            Bind("CampMgr", "ViewNotice", "Guide");
            Bind("CampMgr", "GameCenter", "LocalOnly");
            Bind("ChatUI", "VisibleChannel", "LocalOnly");
            LocalInput();
            Bind("WebViewSection", "Init", "Guide");
            SoloNetwork();
            CampUI();

            var telemetry = app.GetType("Ire.GameCore").Methods
                .Where(m => m.Name.StartsWith("Send_", StringComparison.Ordinal) || m.Name == "SendClearAllQuest")
                .Select(m => m.Name).ToArray();
            Unavailable("GameCore", telemetry);
            LevelProgress();

            Bind("InAppPurchaseMgr", "Init", "LocalShop", true);
            Bind("Shop", "GetPaymentProducts", "ShopPanel", true);
            ShopPrices(Method("ShopTabControl", "SetList"), false);
            ShopPrices(Method("PremiumShopPopup", "SetData"), true);
            Unavailable("InAppPurchaseMgr", "Purchase", "Reissue", "RetrieveProducts");
            var price = Begin(Method("InAppPurchaseMgr", "GetLocalizedPrice"));
            price.Emit(OpCodes.Ldstr, "Free");
            price.Emit(OpCodes.Ret);
            Callback("Shop", "ConfirmPurchase", "OnBuyItem", "Claim", "cur_item");
            Callback("BlackMarketSection", "ConfirmPurchase", "OnTradeItem", "Claim", "cur_trade");
            Bind("CampMgr", "ViewAdsForGem", "Daily", true);
            Callback("TempleTaskViewer", "ViewAds", "OnBuyBuff", "Temple");
            Console.WriteLine("Standalone Unity services linked, local guest and catalog rewards enabled.");
        }
    }
}
