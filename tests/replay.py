"""Replay the operator's local encrypted game requests against an isolated local save."""
import collections
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import parse_qs
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def packet_types():
    with ZipFile(ROOT / "Ire_Game.zip") as archive:
        source = archive.read("BMNet/PACKET_ID.cs").decode("utf-8-sig")
        names = {}
        schemas = {}
        value = -1
        for name, number in re.findall(r"^\s*((?:Req|Res)_\w+)\s*(?:=\s*(\d+)U?)?\s*,?", source, re.M):
            value = int(number) if number else value + 1
            names[value] = name
        for item in archive.namelist():
            if item.startswith("BMNet/") and item.endswith(".cs"):
                fields = re.findall(r"public\s+([\w<>\[\]]+)\s+(\w+)\s*[;=]", archive.read(item).decode("utf-8-sig"))
                schemas[Path(item).stem] = {k: t for t, k in fields}
    return names, schemas


def check(data, kind, schemas, errors, path=""):
    if kind.startswith("List<"):
        if not isinstance(data, list):
            errors.add(path + " expected list")
            return
        for row in data:
            check(row, kind[5:-1], schemas, errors, path + "[]")
    elif kind in ("int", "byte", "long", "uint", "short"):
        if type(data) is not int:
            errors.add(path + " expected integer")
        elif kind == "byte" and not 0 <= data < 256:
            errors.add(path + " byte out of range")
        elif kind == "int" and not -(2**31) <= data < 2**31:
            errors.add(path + " int out of range")
    elif kind in ("string", "DateTime") and not isinstance(data, str):
        errors.add(path + " expected string")
    elif kind == "bool" and type(data) is not bool:
        errors.add(path + " expected boolean")
    elif schemas.get(kind):
        if not isinstance(data, dict):
            errors.add(path + " expected object")
            return
        for field, typ in schemas[kind].items():
            if field not in data:
                errors.add(path + "." + field + " missing")
            else:
                check(data[field], typ, schemas, errors, path + "." + field)


def main():
    if not all((ROOT / name).is_file() for name in ('http_capture.log','ire_players.json')):
        raise SystemExit('Historical replay requires a private http_capture.log and matching ire_players.json at the repository root.')
    names, schemas = packet_types()
    with tempfile.TemporaryDirectory() as tmp:
        save = Path(tmp, "players.json")
        shutil.copyfile(ROOT / "ire_players.json", save)
        os.environ["IRE_DB_PATH"] = str(save)
        # This local capture predates solo play and reports the historical
        # high-volume drops. Match that fixture in its disposable database.
        os.environ["IRE_SOLO"] = "0"
        import ire_server
        from crypto_utils import aes_decode_urlsafe
        assert Path(ire_server.playerdb.path) == save
        client = ire_server.app.test_client()
        seen, errors = collections.Counter(), set()
        malformed = 0
        # This session skips 20002 and 20003, then reports a failed run of
        # locked stage 20004. A rejection must leave both state and save unchanged.
        # The historical save already has eight sockets on serial 25.
        # This capture repeats its expansion eight times after the cap.
        expected_rejections = {71: (80407, 403), 72: (80405, 9997),
                               **{n: (80235, 313) for n in range(102, 110)}}
        rejected = 0
        for line in (ROOT / "http_capture.log").read_text().splitlines():
            if not line.startswith("{"):
                continue
            record = json.loads(line)
            if record.get("path") != "/patch/" or record.get("method") != "POST":
                continue
            raw = record["body"]
            try:
                req = json.loads(aes_decode_urlsafe(parse_qs(raw)["payload"][0]))
            except ValueError:
                malformed += 1
                assert client.post("/patch/", data=raw, content_type="application/x-www-form-urlencoded").status_code == 400
                continue
            pid = req["pid"]
            seen[pid] += 1
            ordinal = sum(seen.values())
            expected = expected_rejections.get(ordinal)
            if expected:
                before = save.read_bytes()
                assert expected[0] == pid
                if pid == 80407:
                    assert json.loads(req["packet"])["quest_index"] == 20004
                if pid == 80235:
                    assert json.loads(req["packet"])["inven_sn"] == 25
            result = client.post("/patch/", data=raw, content_type="application/x-www-form-urlencoded")
            assert result.status_code == 200, (pid, result.status_code)
            outer = json.loads(aes_decode_urlsafe(result.get_data(as_text=True)))
            assert outer["pid"] == pid + 1
            inner = json.loads(outer["packet"])
            if expected:
                assert inner["error_code"] == expected[1] and save.read_bytes() == before, ordinal
                rejected += 1
            elif inner["error_code"] != 0:
                errors.add(f"{pid} returned error {inner['error_code']}")
            else:
                check(inner, names[pid + 1], schemas, errors, names[pid + 1])
        assert rejected == len(expected_rejections)
        print(f"Rejected {malformed} malformed packets and {rejected} invalid operations")
        print(f"Replayed {sum(seen.values())} recorded requests across {len(seen)} packet types")
        for error in sorted(errors):
            print(error)
        if not seen or errors:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
