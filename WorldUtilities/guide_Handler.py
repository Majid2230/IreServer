# guide_Handler.py — unified In‑Game Guide loader/helpers for IRE server
# Reads DB_Data/SystemData_InGameGuide.csv and exposes a singleton `guides`
# with convenient helper methods to fetch and format tips.

from typing import Dict, Any, Optional, List
import os, csv, random, time

# Resolve DB_Data using the same env var the server sets up
SCRIPT_DIR = os.path.abspath(os.path.dirname(__file__))
DB_DIR     = os.path.abspath(os.environ.get("IRE_DB_DATA_DIR", os.path.join(SCRIPT_DIR, "DB_Data")))
CSV_PATH   = os.path.join(DB_DIR, "SystemData_InGameGuide.csv")

def _as_int(v, default=0) -> int:
    try:
        if v is None or v == "":
            return int(default)
        f = float(v)
        i = int(f)
        return i if abs(f - i) < 1e-6 else int(round(f))
    except Exception:
        return int(default)

def _norm_lang(lang: Optional[str]) -> str:
    s = (str(lang or "EN")).strip().upper()
    return s if s in ("KR","EN","JP") else "EN"

class GuideDB:
    """
    Minimal loader for SystemData_InGameGuide.csv (columns: Index,Name,KR,EN,JP).
    The KR/EN/JP fields are often numeric string‑IDs; we don’t have a string table here,
    so we return them as integer IDs and expose a human fallback via 'name'.
    Each normalized row:
      {
        index: int,
        name: str,          # human fallback
        loc: { "KR": int, "EN": int, "JP": int },  # string IDs if present (0 if none)
        text: str,          # resolved text for requested language (fallback to name)
      }
    """
    def __init__(self, path: str = CSV_PATH):
        self.path = path
        self._mtime = 0.0
        self.by_index: Dict[int, Dict[str, Any]] = {}
        self._list: List[int] = []
        self._load(force=True)

    # ---------- IO / caching ----------
    def _load(self, force: bool = False):
        if not os.path.isfile(self.path):
            self.by_index = {}
            self._list = []
            self._mtime = 0.0
            return
        m = os.path.getmtime(self.path)
        if not force and m <= self._mtime:
            return

        by: Dict[int, Dict[str, Any]] = {}
        order: List[int] = []
        with open(self.path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    idx = _as_int(row.get("Index"), 0)
                    if not idx:
                        continue
                    name = (row.get("Name") or "").strip()
                    meta = {
                        "index": idx,
                        "name": name,
                        "loc": {
                            "KR": _as_int(row.get("KR"), 0),
                            "EN": _as_int(row.get("EN"), 0),
                            "JP": _as_int(row.get("JP"), 0),
                        },
                        # 'text' is set lazily by _with_text(...)
                    }
                    by[idx] = meta
                    order.append(idx)
                except Exception:
                    # Skip malformed line and keep going
                    pass

        self.by_index = by
        self._list = order
        self._mtime = m

    def _maybe_reload(self):
        try:
            m = os.path.getmtime(self.path)
            if m > self._mtime:
                self._load(force=True)
        except Exception:
            pass

    # ---------- Row access ----------
    def _with_text(self, row: Dict[str, Any], lang: str) -> Dict[str, Any]:
        """
        Attach a best‑effort 'text' field for the requested language.
        Since KR/EN/JP are usually numeric ids, we fall back to the human Name.
        """
        out = dict(row)
        out["text"] = out.get("name", "")
        out["lang"] = lang
        out["text_id"] = int(out.get("loc", {}).get(lang, 0))
        return out

    def get(self, index: int, lang: str = "EN") -> Optional[Dict[str, Any]]:
        """Get one guide by index (normalized), or None if missing."""
        self._maybe_reload()
        lang = _norm_lang(lang)
        row = self.by_index.get(int(index))
        return self._with_text(row, lang) if row else None

    def list(self, offset: int = 0, limit: int = 200, lang: str = "EN") -> List[Dict[str, Any]]:
        """List guides with pagination."""
        self._maybe_reload()
        lang = _norm_lang(lang)
        sl = self._list[max(0, int(offset)) : max(0, int(offset)) + max(0, int(limit))]
        return [self._with_text(self.by_index[i], lang) for i in sl if i in self.by_index]

    def random_tip(self, lang: str = "EN") -> Optional[Dict[str, Any]]:
        """Return a single random tip (normalized), or None if DB empty."""
        self._maybe_reload()
        if not self._list:
            return None
        lang = _norm_lang(lang)
        idx = random.choice(self._list)
        return self._with_text(self.by_index[idx], lang)

    # ---------- Helper payloads ----------
    def tip_payload(self, lang: str = "EN") -> Optional[Dict[str, Any]]:
        """
        Small, UI‑friendly payload:
          { "index": <int>, "name": "<fallback>", "text": "<fallback|localized>", "lang": "EN", "text_id": <int> }
        """
        tip = self.random_tip(lang)
        if not tip:
            return None
        return {
            "index": tip["index"],
            "name": tip["name"],
            "text": tip["text"],
            "lang": tip["lang"],
            "text_id": tip["text_id"],
        }

# Global singleton with the same name we’ve used elsewhere
guides = GuideDB()

# Simple procedural helpers (optional import style)
def get_guide(index: int, lang: str = "EN") -> Optional[Dict[str, Any]]:
    return guides.get(index, lang)

def get_random_tip(lang: str = "EN") -> Optional[Dict[str, Any]]:
    return guides.random_tip(lang)

def get_random_tip_payload(lang: str = "EN") -> Optional[Dict[str, Any]]:
    return guides.tip_payload(lang)

if __name__ == "__main__":
    # quick manual smoke test
    print(f"[guide_Handler] DB: {CSV_PATH}")
    print("One random tip:", get_random_tip_payload("EN"))
