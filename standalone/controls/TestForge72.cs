// Exercise the exact managed helper shipped in IreExpansion.dll.
using System;
using BMNet;
using Ire;

public static class TestForge72 {
    static void Require(bool flag) {
        if (!flag) throw new Exception("Unexpected Forge EXP or feed filter");
    }
    public static void Main() {
        int cases=0;
        int[] bases={2560,5120,5760,10240,12800,15360};
        int[] caps={40,50,55,60,65,70};
        for(int k=0;k<caps.Length;k++) {
            int unit=bases[k];
            for(int lv=0;lv<=caps[k];lv++) {
                int done=unit*lv*(lv+1)/2;
                foreach(int part in new int[]{0,lv==caps[k]?0:unit*(lv+1)-1})
                for(int count=1;count<=10;count++) {
                    long amount=0;
                    for(int i=0;i<count;i++)
                        amount+=ForgePreview.FeedTenths(128*unit,done,part);
                    Require(amount/10 == 128L*unit*count + ((long)(done+part)*count*90 / 100));
                    Require(amount/10 <= Int32.MaxValue);
                    cases++;
                }
            }
        }
        Require(ForgePreview.FeedTenths(1966080,38169600,0)==363187200L);
        Require(ForgePreview.FeedTenths(10240,2560,1000)/10==13444);
        Require(ForgePreview.InvalidFeed(null));
        Require(ForgePreview.InvalidFeed(new InventoryData {is_lock=true}));
        Console.WriteLine("Forge preview passed "+cases+" cases plus overflow, partial EXP and locked item checks.");
    }
}
