using UnityEngine;

namespace Ire
{
    // These are the same 30 rigs used by combat, including the bounty
    // variants. The first three encounters double as introductory lessons.
    public static class BossPortrait
    {
        const int Columns=6, Rows=5, Side=256, Count=Columns*Rows;
        static readonly Texture2D[] cache=new Texture2D[Count];
        static readonly Texture2D[] cards=new Texture2D[Count];
        static bool unavailable;

        public static int Cell(int id)
        {
            int d=BossArt.Design(id);
            if (d<0 || d>=Count) return -1;
            // First three rows each end with their house's world boss.
            // Bounties occupy the bottom two rows in encounter order.
            if (d<15) return d+d/5;
            if (d<18) return (d-15)*Columns+5;
            return d;
        }

        static Texture2D Upload(Color32[] pixels,int width=Side)
        {
            var t=new Texture2D(width,pixels.Length/width,TextureFormat.RGBA32,false);
            t.wrapMode=TextureWrapMode.Clamp;
            t.filterMode=FilterMode.Bilinear;
            t.hideFlags=HideFlags.HideAndDontSave;
            t.SetPixels32(pixels);
            t.Apply(false,true);
            return t;
        }

        // Separate full-body, native-aspect renders. A detail icon is
        // never resized or read back from the GPU to create a selection card.
        static void ReadCards()
        {
            const int w=291,h=512;
            var sheet=new Texture2D(2,2,TextureFormat.RGBA32,false);
            try {
                using(var stream=typeof(BossPortrait).Assembly.GetManifestResourceStream("Ire.Cards.png")){
                    var bytes=new System.IO.BinaryReader(stream).ReadBytes((int)stream.Length);
                    if(!sheet.LoadImage(bytes)||sheet.width!=5*w||sheet.height!=3*h)
                        throw new System.IO.IOException("Unexpected selection sheet");
                }
                var tile=new Color32[w*h];
                for(int id=0;id<15;id++){
                    var raw=sheet.GetPixels((id%5)*w,(2-id/5)*h,w,h,0);
                    for(int k=0;k<tile.Length;k++)tile[k]=raw[k];
                    cards[id+id/5]=Upload(tile,w);
                }
            }
            finally { Object.Destroy(sheet); }
        }

        // Unity uses bottom-up coordinates. Copy each cell exactly into its
        // own clamped texture to prevent adjacent portraits bleeding through.
        // Reuse the two staging buffers and discard all CPU texture copies.
        static void ReadSheet()
        {
            Texture2D atlas=null;
            try
            {
                using (var stream=typeof(BossPortrait).Assembly.GetManifestResourceStream("Ire.Portraits.png"))
                {
                    if (stream==null) throw new System.IO.IOException("Missing edition portraits");
                    var bytes=new System.IO.BinaryReader(stream).ReadBytes((int)stream.Length);
                    atlas=new Texture2D(2,2,TextureFormat.RGBA32,false);
                    if (!atlas.LoadImage(bytes) || atlas.width!=Side*Columns || atlas.height!=Side*Rows)
                        throw new System.IO.IOException("Unexpected portrait atlas");
                }
                var face=new Color32[Side*Side];
                ReadCards();
                for (int i=0; i<Count; ++i)
                {
                    int x=(i%Columns)*Side, y=(Rows-1-i/Columns)*Side;
                    Color[] source=atlas.GetPixels(x,y,Side,Side,0);
                    for(int n=0;n<face.Length;n++)face[n]=source[n];
                    cache[i]=Upload(face);
                }
            }
            finally { if (atlas!=null) Object.Destroy(atlas); }
        }

        // Codex and encounter previews can resolve a portrait by monster ID
        // without inheriting the icon of a shared stock monster.
        public static Texture Portrait(int id)
        {
            int i=Cell(id);
            if (i<0 || unavailable) return null;
            try
            {
                if (cache[i]==null) ReadSheet();
                return cache[i];
            }
            catch (System.Exception ex)
            {
                unavailable=true;
                for (int k=0; k<Count; ++k)
                {
                    if (cache[k]!=null) Object.Destroy(cache[k]);
                    if (cards[k]!=null) Object.Destroy(cards[k]);
                    cache[k]=cards[k]=null;
                }
                Debug.LogWarning("Boss portraits: "+ex.Message);
                return null;
            }
        }

        public static Texture For(Texture original, SDataMonster monster)
        {
            if (monster==null) return original;
            var portrait=Portrait(monster.Index);
            if (portrait==null) return original;
            // The stock panels release their original resource by this name.
            portrait.name=original==null ? monster.Icon : original.name;
            return portrait;
        }

        public static Texture Card(Texture original, SDataMonster monster)
        {
            var portrait=For(original,monster);
            if (monster==null || unavailable) return portrait;
            int i=Cell(monster.Index);
            if (i<0 || cards[i]==null) return portrait;
            cards[i].name=original==null ? monster.Icon : original.name;
            return cards[i];
        }

        public static string Path(string path)
        {
            switch (path)
            {
                case "UI/Crack/Falsegod_GuildRaidBoss_01": return "UI/Monster/Falsegod_GuildRaidBoss_01";
                case "UI/Crack/Morgan_Boss_01": return "UI/Dungeon/Morgan_DungeonBoss_01";
                case "UI/Crack/EasternAdvocate_Boss_01": return "UI/Dungeon/Samurai_DungeonBoss_01";
                case "UI/Crack/Munin_Boss_01": return "UI/Crack/Munin_EliteBoss_001";
                case "UI/Crack/Dainn_Boss_01": return "UI/Quest/Dainn_Boss_01";
                case "UI/Crack/Kerr_Boss_01": return "UI/Quest/Kerr_Boss_01";
                case "UI/Crack/Bloodwed_Boss_01": return "UI/Quest/Bloodwed_Boss_01";
                case "UI/Crack/Prowler_Boss_01": return "UI/Quest/Prowler_Boss_01";
                default: return path;
            }
        }
    }
}
