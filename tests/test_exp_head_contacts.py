"""Check anatomical regions against the skinned joints used in combat."""
import os
from pathlib import Path
import runpy
import subprocess
import unittest


SRC = Path(__file__).resolve().parents[1] / "expansion"
AUDIT = os.environ.get("IRE_BOSS_AUDIT_DIR")
IMAGE = os.environ.get("IRE_BOSS_MONO_IMAGE")


@unittest.skipUnless(AUDIT and IMAGE, "Requires local Unity references and a local Mono image")
class ContactGeometry(unittest.TestCase):
    def test_muzzles_follow_the_skull(self):
        # The target and region are in the same local coordinate system.
        # Overlap in that space holds through every parent pose and scale.
        source = (SRC / "EncounterMotion.cs").read_text()
        begin = source.index("        void HeadContact()")
        end = source.index("        void PrepareEncounter()", begin)
        methods = source[begin:end] + PROBE
        harness = runpy.run_path(str(Path(__file__).with_name("test_exp_motion.py")))["code"]
        harness = harness.replace("        void Run(int d){", methods + "\n        void Run(int d){")
        harness = harness.replace("Silhouette(id);", "Silhouette(id); geometry[id]=points.ToArray();")
        harness = harness.replace("Sculpt();if", "Sculpt(); HeadContact(); CheckHead(); if")
        refs = Path(AUDIT).resolve() / "ire-audit"
        result = subprocess.run([
            "docker", "run", "--pull=never", "-i", "--rm", "--network", "none",
            "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--tmpfs", "/tmp:rw,size=96m", "-v", f"{refs}:/refs:ro", "-v", f"{SRC}:/src:ro",
            IMAGE, "sh", "-ec",
            "cat >/tmp/check.cs; ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll; "
            "mcs -r:/refs/UnityEngine.dll -out:/tmp/check.exe /tmp/check.cs /src/*Forms.cs; "
            "mono /tmp/check.exe",
        ], text=True, input=harness, capture_output=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.count("Tracked head "), 8)


PROBE = """
        readonly Vector3[][] geometry=new Vector3[32][];
        readonly float[] radius=new float[32];
        readonly Vector3[] center=new Vector3[32];
        void ContactVolume(int index, Vector3 offset, float size){
            if(!exists[index] || radius[index]!=0 || size<=0)
                throw new Exception("Invalid region "+design+" "+index);
            radius[index]=size;
            center[index]=offset;
        }
        void CheckHead(){
            int node;
            float face;
            switch(design){
                case 2: node=1;face=.281f;break;
                case 3: node=1;face=.23f;break;
                case 9: node=3;face=.433f;break;
                case 11: node=2;face=.331f;break;
                case 15: node=2;face=.422f;break;
                case 18:case 23:case 28:node=1;face=1.60f;break;
                default:
                    foreach(float r in radius)if(r>0)throw new Exception("Unrelated rig "+design);
                    return;
            }
            float r2=radius[node]*radius[node];
            if((Z*face-center[node]).sqrMagnitude>r2)
                throw new Exception("Uncovered muzzle "+design);
            int count=0;
            foreach(Vector3 point in geometry[node])
                if((point-center[node]).sqrMagnitude<r2)count++;
            // Check that the region covers real geometry and leaves room
            // outside the head for ornamental spikes, antlers or horns.
            if(count==0 || count==geometry[node].Length)
                throw new Exception("Bad bounds "+design+" "+count);
            Console.WriteLine("Tracked head "+design);
        }
"""
