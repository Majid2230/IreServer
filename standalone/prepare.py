"""Reconstruct an isolated working tree. Source edits belong in overlay/."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

HERE = Path(__file__).resolve().parent


def generated(path):
    if path.is_symlink() or (path.exists() and not (path/'.solo-build').is_file()):
        raise SystemExit(f'Refusing to replace a non-build directory at {path}')


def prepare(base):
    dest = HERE/'src'
    generated(dest)
    index = json.loads((HERE/'base-files.json').read_text())
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        stage = Path(tmp)/'src'
        for name, digest in index.items():
            source = base/name
            if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != digest:
                raise SystemExit('Missing or changed Edition 48 input ' + name)
            target = stage/name.removeprefix('tools/base8/')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        for source in (HERE/'overlay').rglob('*'):
            if source.suffix in ('.py', '.cs') and source.is_file():
                target = stage/source.relative_to(HERE/'overlay')
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        # Use one calendar for offer visibility, order history and cooldowns.
        catalog = stage/'Shop_Handler/catalog.py'
        original = catalog.read_text()
        clock = 'def _now() -> int: return int(time.time())'
        assert original.count(clock) == 1
        catalog.write_text(original.replace(clock, 'from expansion.shop_clock import now as _now'))
        # Keep old save fields, never ship their discontinued menu or combat hooks.
        for pattern in ('expansion/Bridge*.cs','expansion/DespairSlot.cs',
                        'expansion/bridge_slot.py','expansion/bridge_floors.py',
                        'expansion/Crossroads.cs','expansion/Frontier*.cs',
                        'expansion/crossroads.py','expansion/frontier.py','expansion/duel.py',
                        'expansion/honors.py','tests/test_crossing.py','tests/test_crossroads_duels.py',
                        'tests/test_exp_duel.py','tests/test_exp_honors.py','tests/test_frontier.py'):
            for path in stage.glob(pattern):
                path.unlink()
        path = stage/'patch/Android/251/0/bundle_version.txt'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('8')
        for absent in ('admin_handler.py', 'Shop_Handler/templates/grants.html',
                       'expansion/CampaignWin.cs', 'expansion/campaign_batch.py',
                       'expansion/PracticeHP.cs', 'expansion/EclipsePanel.cs',
                       'expansion/Map.cs', 'DB_Data/Gear46.json', 'ire_players.json', 'checks.json'):
            if (stage/absent).exists():
                raise SystemExit('Unexpected generated or private source ' + absent)
        (stage/'.solo-build').touch()
        if dest.exists():
            shutil.rmtree(dest)
        stage.rename(dest)
    # The bake command also writes a .solo-build marker. Clear obsolete generated
    # code here so changing the set of inputs cannot leave an old class behind.
    baked = HERE/'baked87'
    generated(baked)
    if baked.exists():
        shutil.rmtree(baked)
    print('Reconstructed the standalone source tree from', len(index), 'verified base inputs.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=HERE.parent, help='Edition 48 root')
    prepare(parser.parse_args().root.resolve())
