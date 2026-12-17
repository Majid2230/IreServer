// Run against the linked game assembly. All test drops share an ID to
// exercise QuestRecorder's merge without starting a Unity scene.
using System;
using Ire;
using BMNet;

public static class TestDungeonLoot
{
    static ItemData Fragment(int id){
        return new ItemData { item_index=id, item_count=1, item_type=300 };
    }
    static void Verify(bool ok, string name){
        if(!ok)throw new Exception(name);
    }
    public static void Main(){
        int cases=0;
        foreach(int room in new int[]{215003,215013,215023}){
            int fragment=room==215003?97350:room==215013?97352:97353;
            for(int mask=0;mask<8;mask++)for(int reverse=0;reverse<2;reverse++){
                var game=new Res_CreateDungeon();
                var dungeon=new DungeonInfoData{dungeon_index=room};
                var boss=new SpawnBossData{parts1_item=Fragment(fragment),parts3_item=Fragment(fragment)};
                boss.drop_items.Add(Fragment(fragment));
                dungeon.boss_data.Add(boss);
                game.dungeonData.Add(dungeon);
                GameMgr.response=game;
                var recorder=new QuestRecorder(null);
                var drops=new ItemData[]{boss.drop_items[0],boss.parts1_item,boss.parts3_item};
                for(int step=0;step<3;step++){
                    int k=reverse==0?step:2-step;
                    if((mask&(1<<k))!=0)recorder.PickupDropItems(new ItemData[]{drops[k]});
                }
                int breaks=((mask>>1)&1)+((mask>>2)&1);
                int picked=(mask&1)+breaks;
                for(int retry=0;retry<2;retry++){
                    var report=DungeonLoot.Receipt(recorder);
                    int amount=report.Count==0?0:report[0].item_count;
                    Verify(report.Count<=1 && (report.Count==0 || report[0].item_index==fragment),"wrong fragment");
                    // If the roll was entirely missed the server applies its saved minimum.
                    Verify(Math.Max(1,amount)==1+breaks,"missed or duplicated fragment");
                    Verify((picked==0 && recorder.DropItems.Count==0) ||
                           (picked>0 && recorder.DropItems[0].item_count==picked),"mutated original receipt");
                }
                Verify(DungeonLoot.Receipt(new QuestRecorder(null)).Count==0,"wrong recorder");
                recorder.Clear();
                Verify(DungeonLoot.Receipt(recorder).Count==0,"cleared queue");
                cases++;
            }
        }
        GameMgr.response=null;
        var other=new QuestRecorder(null);
        other.PickupDropItems(new ItemData[]{Fragment(97350)});
        Verify(DungeonLoot.Receipt(other)[0].item_count==1,"non-dungeon drops");
        Console.WriteLine("Dungeon pickup order, repeats and overlap checks passed "+cases);
    }
}
