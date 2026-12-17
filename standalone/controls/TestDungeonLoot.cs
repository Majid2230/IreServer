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
        // Room backups deserialize earlier pickups as new ItemData objects.
        // A matching Amber in the recorder is not proof the boss drop arrived.
        foreach(int room in new int[]{215003,215013,215023}){
            foreach(int amber in new int[]{97200,97201,97202}){
                for(int mask=0;mask<8;mask++){
                    var game=new Res_CreateDungeon();
                    var dungeon=new DungeonInfoData{dungeon_index=room};
                    var boss=new SpawnBossData();
                    boss.drop_items.Add(Fragment(amber));
                    dungeon.boss_data.Add(boss);
                    game.dungeonData.Add(dungeon);
                    GameMgr.response=game;
                    var recorder=new QuestRecorder(null);
                    var earlier=Fragment(amber);
                    earlier.item_count=6;
                    if((mask&1)!=0)recorder.PickupDropItems(new ItemData[]{earlier});
                    if((mask&2)!=0)recorder.PickupDropItems(new ItemData[]{boss.drop_items[0]});
                    if((mask&4)!=0)recorder.PickupDropItems(new ItemData[]{Fragment(amber)});
                    int mobs=6*(mask&1)+((mask>>2)&1);
                    for(int retry=0;retry<2;retry++){
                        var receipt=DungeonLoot.Receipt(recorder);
                        int total=receipt.Count==0?0:receipt[0].item_count;
                        Verify(Math.Max(1,total)==mobs+1,"lost or repeated Amber");
                        int picked=mobs+((mask>>1)&1);
                        Verify((picked==0 && recorder.DropItems.Count==0) ||
                               (picked>0 && recorder.DropItems[0].item_count==picked),"mutated Amber");
                    }
                    recorder.Clear();
                    cases++;
                }
            }
        }
        SystemDataMgr.Instance.MonsterMgr.Initialize(new SDataMonster[]{
            new SDataMonster{ Index=1,Resource="Normal/guard" },
            new SDataMonster{ Index=2,Resource="LesserBoss/leader" },
            new SDataMonster{ Index=3,Resource="Boss/leader" }
        });
        foreach(int kind in new int[]{2,3}){
            for(int mask=0;mask<4;mask++)for(int reverse=0;reverse<2;reverse++){
                var quest=new Res_CreateQuest();
                var guard=new SpawnMonsterData{index=1};
                var boss=new SpawnMonsterData{index=kind};
                var drops=new ItemData[]{new ItemData{item_type=1,item_index=35000,item_count=1},
                                         new ItemData{item_type=1,item_index=35000,item_count=1}};
                guard.drop_items.Add(drops[0]);
                boss.drop_items.Add(drops[1]);
                quest.monster_data.Add(guard);
                quest.monster_data.Add(boss);
                GameMgr.response=quest;
                var recorder=new QuestRecorder(null);
                for(int step=0;step<2;step++){
                    int idx=reverse==0?step:1-step;
                    if((mask&(1<<idx))!=0)recorder.PickupDropItems(new ItemData[]{drops[idx]});
                }
                for(int retry=0;retry<2;retry++){
                    var receipt=DungeonLoot.CampaignReceipt(recorder);
                    int total=receipt.Count==0?0:receipt[0].item_count;
                    Verify(Math.Max(1,total)==1+(mask&1),"wrong campaign weapon count");
                    Verify((mask==0?0:recorder.DropItems[0].item_count)==(mask&1)+(mask>>1),"changed recorder");
                }
                recorder.Clear();
                Verify(DungeonLoot.CampaignReceipt(recorder).Count==0,"campaign state leaked");
                cases++;
            }
        }
        GameMgr.response=null;
        var other=new QuestRecorder(null);
        other.PickupDropItems(new ItemData[]{Fragment(97350)});
        Verify(DungeonLoot.Receipt(other)[0].item_count==1,"non-dungeon drops");
        Console.WriteLine("Campaign and dungeon pickup order, repeats and overlap checks passed "+cases);
    }
}
