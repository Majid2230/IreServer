"""Verify the embedded sheets and exercise the client lookup with marker pixels."""
import os
from pathlib import Path
import struct
import subprocess
import unittest

SRC = Path(__file__).resolve().parents[1] / "expansion"
MONO = os.environ.get("IRE_BOSS_MONO_IMAGE")


class Sheets(unittest.TestCase):
    def test_atlas_layout(self):
        for name, rows, cols, side in (("Portraits", 5, 6, 256), ("Tokens", 3, 8, 128)):
            with (SRC / (name + ".png")).open("rb") as stream:
                header = stream.read(26)
            self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", header[16:24]), (cols * side, rows * side))
            if name == "Tokens":
                self.assertEqual(header[25], 6)  # RGBA

    def test_unique_opaque_portraits_and_cutouts(self):
        try:
            from PIL import Image, ImageStat
        except ImportError:
            self.skipTest("Pixel audit requires Pillow")
        for name, rows, cols, side in (("Portraits", 5, 6, 256), ("Tokens", 3, 8, 128)):
            with Image.open(SRC / (name + ".png")) as sheet:
                pixels = set()
                for row in range(rows):
                    for col in range(cols):
                        x, y = col * side, row * side
                        cell = sheet.crop((x, y, x + side, y + side)).convert("RGBA")
                        pixels.add(cell.tobytes())
                        alpha = cell.getchannel("A")
                        if name == "Portraits":
                            self.assertEqual(alpha.getextrema(), (255, 255))
                            for size in (48, 96):
                                gray = cell.resize((size, size)).convert("L")
                                self.assertGreater(ImageStat.Stat(gray).stddev[0], 20)
                        else:
                            self.assertEqual(alpha.getextrema(), (0, 255))
                            self.assertGreater(alpha.histogram()[255], side ** 2 // 10)
                self.assertEqual(len(pixels), rows * cols)

    @unittest.skipUnless(MONO, "Set IRE_BOSS_MONO_IMAGE to test the C# client")
    def test_lookup_and_recycling(self):
        src = (SRC / "BossArt.cs").read_text()
        start = src.index("internal static int Design(int id)")
        design = src[start:src.index("\n        }", start)+10]
        run = subprocess.run([
            "docker", "run", "--pull=never", "--rm", "-i", "--network", "none",
            "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--tmpfs", "/tmp:rw,size=96m", "-v", f"{SRC}:/src:ro", MONO,
            "sh", "-ec", "cat >/tmp/test.cs; mcs -out:/tmp/test.exe "
            "-resource:/src/Portraits.png,Ire.Portraits.png -resource:/src/Cards.png,Ire.Cards.png /tmp/test.cs "
            "/src/BossPortrait.cs; mono /tmp/test.exe"
        ], input=HARNESS.replace("/*DESIGN*/", design), text=True,
            capture_output=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("75 encounters, 30 portraits, 15 cards", run.stdout)


HARNESS = """
using System;
using UnityEngine;
namespace UnityEngine {
    public class Object {public static void Destroy(Object o){}}
    public class Texture : Object { public string name; }
    public struct Color32 {
        public byte r,g,b,a;
        public Color32(byte x, byte y, byte z, byte w){r=x;g=y;b=z;a=w;}
    }
    public struct Color {
        public Color32 pixel;
        public static implicit operator Color32(Color c){return c.pixel;}
    }
    public enum TextureFormat { RGBA32 }
    public enum TextureWrapMode { Clamp }
    public enum FilterMode { Bilinear }
    public enum HideFlags { HideAndDontSave }
    public static class Mathf {
        public static int Clamp(int x,int a,int b){return Math.Min(b,Math.Max(x,a));}
        public static float Min(float a,float b){return Math.Min(a,b);}
        public static float Clamp01(float x){return Math.Min(1,Math.Max(0,x));}
    }
    public static class Debug {public static void LogWarning(string s){throw new Exception(s);}}
    public class Texture2D : Texture {
        public static int reads,uploads;
        public int width,height;
        public TextureWrapMode wrapMode;public FilterMode filterMode;public HideFlags hideFlags;
        public Color32[] pixels;
        public Texture2D(int w,int h,TextureFormat f,bool mip){width=w;height=h;}
        public bool LoadImage(byte[] b){
            reads++;width=b[18]*256+b[19];height=b[22]*256+b[23];return true;
        }
        public Color[] GetPixels(int x,int y,int w,int h,int m){
            if(x%w!=0||y%h!=0||!((w==256&&h==256)||(w==291&&h==512)))throw new Exception("Bleed");
            byte marker=(byte)(1+((w==291?2:4)-y/h)*6+x/w);
            var p=new Color[w*h];
            for(int i=0;i<p.Length;i++)
                p[i].pixel=new Color32(marker,(byte)(i%w),(byte)(i/w),255);
            return p;
        }
        public void SetPixels32(Color32[] p){pixels=(Color32[])p.Clone();}
        public void Apply(bool a,bool b){uploads++;}
    }
}
namespace Ire {
    public class SDataMonster {public int Index;public string Icon;}
    public static class WesternVigil { public static Texture Image(Texture original) { return original; } }
    public static class BossArt { /*DESIGN*/ }
    public static class Test {
        static Texture original=new Texture{name="stock"};
        static int n;
        static void Check(int id, int cell, bool tall){
            var m=new SDataMonster{Index=id,Icon="fallback"};
            if(BossPortrait.Cell(id)!=cell)throw new Exception("Index "+id);
            Texture first=BossPortrait.For(original,m),card=BossPortrait.Card(original,m);
            if(cell<0){
                if(first!=original||card!=original)throw new Exception("Stock "+id);
                return;
            }
            n++;
            var face=first as Texture2D;
            var tile=card as Texture2D;
            if(face==null||tile==null||face.name!="stock"||tile.name!="stock")
                throw new Exception("Missing "+id);
            if(face.width!=256||face.height!=256||tile.height!=(tall?512:256))
                throw new Exception("Size "+id);
            for(int j=0;j<face.pixels.Length;j+=271){
                var c=face.pixels[j];
                if(c.r!=cell+1||c.g!=j%256||c.b!=j/256)throw new Exception("Coordinates "+id);
            }
            foreach(int col in new[]{0,128,255}){
                var sample=tile.pixels[128*(tall?291:256)+col];
                if(sample.r!=cell+1||sample.g!=col||sample.b!=128)
                    throw new Exception("Clipped "+id);
            }
        }
        public static void Main(){
            for(int i=0;i<15;i++)Check(181000+i,i+i/5,true);
            for(int i=0;i<3;i++)Check(182000+i,i,true);
            for(int d=0;d<3;d++)for(int g=0;g<15;g++)Check(181101+20*d+g,6*d+5,false);
            for(int i=0;i<12;i++)Check(182901+i,18+i,false);
            if(n!=75)throw new Exception("Roster");
            Check(181018,14,true); // Veil has a separate HUD but shares the encounter card.
            for(int i=0;i<50;i++){
                Check(181012,14,true);Check(181002,2,true);Check(182901,18,false);
                Check(179000,-1,false);
            }
            foreach(int id in new[]{180999,181015,181116,181136,181156,182003,182900,182913})
                Check(id,-1,false);
            if(Texture2D.reads!=2||Texture2D.uploads!=45)throw new Exception("Repeated decode");
            Console.WriteLine("75 encounters, 30 portraits, 15 cards");
        }
    }
}
"""
