using System;
using UnityEngine;

namespace Ire
{
    // dfGUI controls own their atlas. Never replace the manager's atlas, as
    // the actual item icon, grade and equip marker each have their own sprite.
    public sealed class RarityFrames : MonoBehaviour
    {
        const string Myth = "Frame_Item_Mythical";
        const string Chaos = "Frame_Item_Chaos";
        const string Fallback = "Frame_Item_Legendary";
        const int Size = 128;
        static dfAtlas artwork;
        static bool failed;
        [SerializeField] dfAtlas original;

        static bool Custom(string name) { return name == Myth || name == Chaos; }

        // Called at the start of each native name setter, before dfGUI looks
        // up the UVs. Ordinary controls take no component or atlas lookups.
        public static string Sprite(dfSprite view, string name)
        {
            if (!Custom(name) && !Custom(view.SpriteName)) return name;
            dfAtlas next = Select(view, view.Atlas, ref name);
            view.Atlas = next;
            return name;
        }
        public static string Panel(dfPanel view, string name)
        {
            if (!Custom(name) && !Custom(view.BackgroundSprite)) return name;
            dfAtlas next = Select(view, view.Atlas, ref name);
            view.Atlas = next;
            return name;
        }
        public static string Button(dfInteractiveBase view, string name)
        {
            if (!Custom(name) && !Custom(view.BackgroundSprite)) return name;
            dfAtlas next = Select(view, view.Atlas, ref name);
            view.Atlas = next;
            return name;
        }

        static dfAtlas Select(dfControl view, dfAtlas current, ref string name)
        {
            // A recycled row may move between either custom tier and any
            // native background. Keep its own source atlas across those swaps.
            var marker = view.GetComponent<RarityFrames>();
            if (!Custom(name))
                return current == artwork && marker != null ? marker.original : current;
            if (artwork == null && !failed && current != null && current.Material != null)
            {
                try { artwork = Build(current); }
                catch (Exception e)
                {
                    failed = true;
                    Debug.LogWarning("[Solo] Rarity atlas unavailable: " + e.Message);
                }
            }
            if (artwork == null)
            {
                name = Fallback;
                return current;
            }
            if (current != artwork)
            {
                if (marker == null) marker = view.gameObject.AddComponent<RarityFrames>();
                marker.original = current;
            }
            return artwork;
        }

        static dfAtlas Build(dfAtlas source)
        {
            // Share one 128 KiB RGBA sheet, using the original UI shader and
            // icon dimensions. Half-texel insets keep the two halves separate.
            var pixels = new Color32[Size*Size*2];
            for (int y = 0; y < Size; ++y)
            for (int x = 0; x < Size; ++x)
            {
                int i = y*Size*2+x;
                pixels[i] = Pixel(x,y,false);
                pixels[i+Size] = Pixel(x,y,true);
            }
            var texture = new Texture2D(Size*2, Size, TextureFormat.RGBA32, false);
            texture.name = "Rift rarity frames";
            texture.filterMode = FilterMode.Bilinear;
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            var material = new Material(source.Material);
            material.mainTexture = texture;
            var native = source[Fallback];
            Vector2 size = native == null ? new Vector2(Size,Size) : native.sizeInPixels;
            var host = new GameObject("Rift rarity frames");
            var atlas = host.AddComponent<dfAtlas>();
            atlas.Material = material;
            for (int i = 0; i < 2; ++i)
                atlas.AddItem(new dfAtlas.ItemInfo {
                    name = i == 0 ? Myth : Chaos,
                    region = new Rect((i*Size+.5f)/(2*Size), .5f/Size, (Size-1f)/(2*Size), (Size-1f)/Size),
                    sizeInPixels = size, texture = texture
                });
            DontDestroyOnLoad(host);
            return atlas;
        }

        // Distances are in texels. Smooth one-pixel edges let the same
        // ornament read on small loot tiles and on the larger item panel.
        static float Unit(float f) { return f < 0 ? 0 : f > 1 ? 1 : f; }
        static float Line(float d, float width) { return Unit(width+.5f-Math.Abs(d)); }
        static int Mix(int a, int b, float amount)
        {
            float t = Unit(amount);
            int r = (int)((a>>16)*(1-t) + (b>>16)*t);
            int g = (int)(((a>>8)&255)*(1-t) + ((b>>8)&255)*t);
            int u = (int)((a&255)*(1-t) + (b&255)*t);
            return (r<<16) | (g<<8) | u;
        }

        static Color32 Pixel(int ix, int iy, bool chaos)
        {
            float x = ix-63.5f, y = iy-63.5f;
            float a = Math.Abs(x), b = Math.Abs(y);
            float u = Math.Max(a,b), v = Math.Min(a,b);
            // Octagonal bezel, deeper cuts in the Chaos corners.
            float cut = chaos ? 14 : 9;
            float edge = Math.Min(64-u, (128-cut-u-v)*.7071f);
            if (edge < 0) return new Color32(0,0,0,0);
            float r = (float)Math.Sqrt(x*x+y*y);
            float phase = (float)Math.Atan2(y,x);
            float light = Unit(.52f + (y-x)/210f);
            int ink = chaos ? 0x160914 : 0x071831;
            int shade = chaos ? 0x77132d : 0x174785;
            int glow = chaos ? 0xff341f : 0x09dfce;
            int fire = chaos ? 0xff962c : 0x70ffff;
            int silver = chaos ? 0xffefa6 : 0xeeffff;

            // A dark centre keeps the icon readable. The brightest part of
            // the halo sits beyond the silhouette and inside the frame.
            float halo = Unit(1-Math.Abs(r-51)/33);
            int color = Mix(ink, shade, .12f+.7f*halo+.14f*light);
            color = Mix(color, glow, .31f*halo*halo);
            if (chaos)
            {
                // A cracked eclipse with radial, angular veins of magma.
                float split = (float)Math.Sin(9*phase + r*.075f + Math.Abs(r-46)*.14f);
                float crack = split*r*.105f;
                float flare = Unit((r-24)/24);
                color = Mix(color, 0x330718, Line(crack,2.4f)*flare);
                color = Mix(color, glow, Line(crack,.94f)*flare);
                color = Mix(color, fire, Line(crack,.28f)*flare);
                float ring = r-44-1.7f*(float)Math.Sin(8*phase);
                color = Mix(color, 0x350917, Line(ring,3));
                color = Mix(color, glow, Line(ring,1.2f));
                color = Mix(color, fire, Line(ring,.44f)*Unit(.6f+split));
                // The outer silhouette has opposing pairs of obsidian teeth.
                float thorn = u-51+Math.Abs(v-22)*.84f;
                color = Mix(color, 0x2c0712, Unit(thorn-2));
                color = Mix(color, glow, Line(thorn-3,1.05f));
            }
            else
            {
                // Silver double orbit with a compass rose and minute marks.
                float tick = (float)Math.Cos(32*phase);
                color = Mix(color, 0x3373ae, Line(r-41,.75f));
                color = Mix(color, fire, Line(r-47,.68f)*.82f);
                color = Mix(color, silver, Line(r-44,2.1f)*Unit((tick-.74f)*4));
                color = Mix(color, glow, Line((a+b-60)*.7071f,.78f)*.7f);
                float star = (u-39)*.26f-v;
                color = Mix(color, 0x2b6bad, Unit(star+1.7f));
                color = Mix(color, silver, Unit(star-.2f));
            }

            // Metal edge and continuous coloured rim. The two silhouettes
            // remain distinguishable when the artwork is desaturated.
            if (edge < 10)
            {
                int metal = Mix(chaos ? 0x752233 : 0x183478, fire, light);
                color = Mix(color, ink, Unit(10-edge));
                color = Mix(color, metal, Line(edge-5,3));
                color = Mix(color, glow, Line(edge-5.6f,1.8f));
                color = Mix(color, silver, Line(edge-3,.7f)*(.52f+.48f*light));
                color = Mix(color, fire, Line(edge-8,.6f));
                color = Mix(color, ink, Unit(2.4f-edge));
            }
            // Riveted corners. A separate luminous lozenge sits on each
            // cardinal side, pointed inwards on Chaos, faceted on Mythical.
            float corner = (u+v-95)*.7071f;
            if (corner > 0 && edge > 1)
            {
                float seam = Math.Abs(u-v);
                color = Mix(color, ink, Unit(corner));
                color = Mix(color, Mix(shade, fire, light), Line(corner-2,1.1f));
                color = Mix(color, glow, Line(seam-6,1.5f));
                float stone = Math.Abs(corner-10)+seam*.63f;
                color = Mix(color, fire, Unit(6-stone));
                color = Mix(color, silver, Unit(3-stone));
            }
            float gem = chaos ? Math.Max(58-u+v*.72f-12,u-59+v*.32f)
                              : Math.Abs(u-55)+v*.58f-7;
            color = Mix(color, ink, Unit(2-gem));
            color = Mix(color, silver, Line(gem,.85f));
            color = Mix(color, glow, Unit(-gem-1));
            color = Mix(color, fire, Unit(-gem-2)*Unit(.6f+(u-54)*.3f));
            color = Mix(color, silver, Line(v,1)*Unit(-gem-2));
            // Inventory and reward prefabs draw the rank in the upper left
            // and up to two lines of text along the foot of the tile.
            float label = Unit((37-iy)/15f);
            float rank = Unit((iy-79)/16f)*Unit((81-ix)/24f);
            color = Mix(color, 0x070711, .90f*Math.Max(label,rank)*Unit((edge-4)/5f));
            // dfGUI can batch an icon from the native atlas behind this
            // material in detail popups. Keep the centre translucent even
            // in that draw order, with an opaque bevel only at the edge.
            float opacity = .22f + .26f*Unit((r-24)/22);
            opacity += (1-opacity)*Unit((16-edge)/7);
            return new Color32((byte)(color>>16), (byte)(color>>8), (byte)color,
                               (byte)(255*opacity*Unit(edge)+.5f));
        }
    }
}
