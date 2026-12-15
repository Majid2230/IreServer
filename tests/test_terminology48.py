"""Check player-facing strings in both Unity payloads and the server export."""
import csv
from pathlib import Path
import unittest
from expansion import terminology
from test_exp_plus import unity_rows

ROOT=Path(__file__).resolve().parents[1]

class Terms(unittest.TestCase):
    def test_word_boundaries(self):
        self.assertEqual(terminology.translate("God's lords, Lord, GODS, blessings and Blessing"),
                         "King's kings, King, KINGS, aid and Aid")
        for resource in ("FalseGod", "BlessingIcon", "Overlord", "Goddess"):
            self.assertEqual(terminology.translate(resource),resource)

    def test_live_catalogs(self):
        revision=int((ROOT/'patch/Android/251/0/bundle_version.txt').read_text())
        if revision<48:self.skipTest("Needs revision 48")
        for table in ("Localize_EN","Crack","Item","Quest"):
            with (ROOT/f'DB_Data/SystemData_{table}.csv').open(encoding="utf-8-sig") as f:
                rows=list(csv.DictReader(f))
            for row in rows:
                for key in ("Name","Contents","Tooltip"):
                    self.assertIsNone(terminology.WORDS.search(row.get(key,"")),row.get(key))
            if table=="Localize_EN":
                local=rows
                labels={v["Keyword"]:v for v in rows}
                for key in ("Berserker","BerserkerDeactivate","80550","99220","3150131"):
                    for field in ("Contents","Tooltip"):
                        self.assertIn("at 30% HP or less",labels[key][field])
        try:import UnityPy
        except ImportError:self.skipTest("Needs UnityPy")
        def strings(rows):
            return [(r['Keyword'], *(r.get(k,'').replace('\r\n','\n') for k in ('Name','Contents','Tooltip'))) for r in rows]
        for name in ("localize.en","localize.fallback"):
            live=strings(unity_rows(name,"Localize_EN"))
            self.assertTrue(live==strings(local),name)
