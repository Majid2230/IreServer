// Use the supplied BMNet packet and crypto implementation. The project omits
// JsonFx.Json, so only the serializer interface is adapted for this Mono test.
using System;
using System.Linq;
using System.Net;
using System.Text;
using System.Collections.Specialized;
using BMNet;
#if !ORIGINAL_CLIENT
using System.Web.Script.Serialization;
namespace JsonFx.Json {
    public static class JsonWriter {
        public static string Serialize(object value) { return new JavaScriptSerializer().Serialize(value); }
    }
    public static class JsonReader {
        public static T Deserialize<T>(string value) { return new JavaScriptSerializer().Deserialize<T>(value); }
    }
}

#endif

class Probe {
    static WebClient client = new WebClient();
    static string endpoint;
    static int packets;
    static void Expect(bool ok, string detail) {
        if (!ok) throw new Exception(detail);
    }
    static T Send<T>(object body) where T : ResponseBase {
        var method = typeof(PurePacket).GetMethod("Create").MakeGenericMethod(body.GetType());
        PurePacket request = (PurePacket)method.Invoke(null, new object[] {body});
        var fields = new NameValueCollection {{"payload", request.Serialize()}};
        var data = client.UploadValues(endpoint, fields);
        string cookie = client.ResponseHeaders["Set-Cookie"];
        if (cookie != null) client.Headers["Cookie"] = cookie;
        var response = PurePacket.Deserialize(Encoding.UTF8.GetString(data));
        Expect(response.pid == request.pid + 1, "unexpected response ID");
        T parsed = response.GetPacket<T>();
        Expect(parsed.error_code == 0, typeof(T).Name + " error " + parsed.error_code);
        packets++;
        return parsed;
    }

    static void Main(string[] args) {
        string root = "http://127.0.0.1:8080";
        string device = "test-" + args[0];
        bool resume = args[1] == "resume";
        var build = args[0].Replace(".", "");
        Expect(client.DownloadString(root + "/service/serviceCheck") == "0", "service down");
        endpoint = client.DownloadString(root + "/svr_info/Android/svr_" + args[0] + ".txt");
        Expect(endpoint == root + "/patch/", "wrong endpoint " + endpoint);
        var version = Send<Res_CheckVersion>(new Req_CheckVersion {device_uid=device,version_string=args[0],os_type_I0_A1=1});
        Expect(version.udid == device && version.file_url == endpoint, "version");
        string path = version.file_url + "Android/" + build + "/";
        string revision = client.DownloadString(path + "bundle_version.txt");
        foreach (string name in new[] {"defaultdata.10birds", "premiumshop.10birds", "localize.en"}) {
            byte[] bundle = client.DownloadData(path + revision + "/" + name);
            Expect(Encoding.ASCII.GetString(bundle, 0, 5) == "Unity", "bad bundle " + name);
        }
        var login = Send<Res_Login>(new Req_Login {android_uid=device, device_type=2});
        if (!resume) {
            Expect(login.character_sn == 0, "expected a new account");
            var created = Send<Res_CharacterCreate>(new Req_CharacterCreate {character_name="Tester"+build,weapon_item_type=3,device_type=2});
            Expect(created.character_data.character_sn > 0 && created.quest_index == 20000, "create");
        } else Expect(login.character_sn > 0, "account missing after restart");
        var player = Send<Res_GetMyCharacterData>(new Req_GetMyCharacterData {device_type=2});
        Expect(player.character_data.character_name == "Tester"+build && player.achievement_list.Count > 0, "profile");
        var inv = Send<Res_GetInventoryData>(new Req_GetInventoryData());
        Expect(inv.inven_data.Count >= 7 && inv.inven_data.Any(i=>i.item_state==1), "equipment");
        Expect(inv.inven_index == 1 && inv.presetslot_count >= 1, "inventory tier / presets");
        var store = Send<Res_MyShopInfo>(new Req_MyShopInfo());
        var subscription = store.product_data.Single(r=>r.index==125101);
        if (!resume) {
            var pack = Send<Res_PremiumShopBuyItem>(new Req_PremiumShopBuyItem {index=125101,device_type=2});
            Expect(pack.remain_gem==player.character_data.character_gem+1200, "free local grant");
            Expect(pack.reward_items.Any(i=>i.item_index==97400 && i.get_item_count==2), "keys missing");
            Expect(pack.get_data.buy_count==1 && pack.get_data.re_buy_date.Year>=2020, "renewal");
        } else {
            Expect(subscription.buy_count==1 && inv.inven_data.Any(i=>i.item_index==97400 && i.item_count>=2),
                   "local purchase lost");
        }
        Send<Res_Campzone>(new Req_Campzone());
        var map = Send<Res_Worldzone>(new Req_Worldzone());
        Expect(map.expedition.Single().expedition_index == 185040 && map.boss.Count == 0, "early map");
        var quests = Send<Res_GetMyQuestList>(new Req_GetMyQuestList());
        if (resume) {
            // WebController marks every listed difficulty as cleared, even for rank zero.
            var cleared = quests.quest_info.Single(q=>q.quest_index==20001);
            Expect(cleared.clear_rank_info.Single().quest_level==1 && cleared.clear_rank_info[0].clear_Rank==2, "rank lost");
            Expect(!quests.quest_info.Any(q=>q.quest_index==20002), "unplayed stage marked clear");
            var next = Send<Res_CreateQuest>(new Req_CreateQuest {quest_index=20002, quest_level=1});
            Expect(next.monster_data.Count>0, "next stage locked after restart");
            Send<Res_FailQuest>(new Req_FailQuest());
            Expect(player.character_data.character_gold > 0 && player.character_data.character_exp > 0, "reward lost");
            Expect(inv.inven_data[0].is_lock, "item lock lost");
        } else {
            Expect(quests.quest_info.Count==0, "new player already has clears");
            Send<Res_ItemLock>(new Req_ItemLock {inven_sn=inv.inven_data[0].inven_sn, islock=true});
            foreach (int index in new[] {20000,20001}) {
                var stage = Send<Res_CreateQuest>(new Req_CreateQuest {quest_index=index, quest_level=1});
                Expect(stage.monster_data.Count>0 && stage.monster_data.All(m=>m.uid.Length>0 && m.index>0), "spawns");
                var result = Send<Res_SuccessQuest>(new Req_SuccessQuest {quest=new[]{true,true,true,false,false}, isdamage=true});
                Expect(result.is_new_clear && result.quest_index==index, "quest not cleared");
            }
        }
        Console.WriteLine("BMNet {0} {1} OK, {2} encrypted exchanges", args[0], args[1], packets);
    }
}
