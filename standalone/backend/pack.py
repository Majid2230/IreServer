"""Build a deterministic, allowlisted catalog from an already-baked game release."""
import argparse
import ast
import csv
import hashlib
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'src'
OUT = HERE / 'release/ire-data.zip'


def make(catalog, output, preview=False):
    catalog = catalog.resolve()
    patch = catalog / 'patch/Android/251'
    version = (patch/'0/bundle_version.txt').read_text()
    if version != ('48' if preview else '106') or json.loads((catalog/'checks.json').read_text())['revision'] != int(version):
        raise ValueError('Rebuild the full revision before making this archive')
    if not preview:
        with (catalog/'DB_Data/SystemData_Item.csv').open(encoding='utf-8-sig') as fh:
            if any(row['Index'] == '3150000' for row in csv.DictReader(fh)):
                raise ValueError('Private test equipment in live item table')
    entries = {}

    def add(name, data):
        if name in entries:
            raise ValueError('Duplicate ' + name)
        if name.endswith('.py'):
            ast.parse(data, filename=name, feature_version=(3, 11))
            if (b'IRE_TEST_UNLIMITED' in data or b'from admin_handler' in data
                    or 'campaign_batch' in name or b'campaign_batch' in data):
                raise ValueError('Detected testing paths in ' + name)
        entries[name] = data

    # Use the same game logic and save transactions as the desktop build.
    for name in ('player_db.py', 'bmnet_handler.py', 'ire_server.py'):
        text = (SRC/name).read_text()
        if name == 'ire_server.py':
            # Android has no command-line entrypoint or external HTTP listener.
            text = text.split('if __name__ == "__main__":')[0]
        add(name, text.encode())
    for group in ('QuestsHandlers', 'Shop_Handler', 'WorldUtilities', 'expansion'):
        for path in sorted((SRC/group).glob('*.py')):
            add(str(path.relative_to(SRC)), path.read_bytes())
    # Use the existing game's wire encoding. The source overlay never supplies
    # a second copy of its compatibility constant or any signing material.
    (line,) = [s for s in (SRC/'crypto_utils.py').read_text().splitlines() if s.startswith('AES_KEY = ')]
    pattern = ast.parse(line).body[0].value.func.value
    assert pattern.func.attr == 'ljust' and len(pattern.args) == 2
    value = ast.literal_eval(pattern.func.value).encode('ascii')
    length = ast.literal_eval(pattern.args[0])
    padding = ast.literal_eval(pattern.args[1]).encode('ascii')
    expr = f"{value!r}.ljust({length}, {padding!r})"
    codec = (HERE/'crypto_utils.py.in').read_text()
    add('crypto_utils.py', codec.replace('__BASE_GAME_CODEC__', expr).encode())
    checks = (SRC/'client_check.py').read_text()
    header = checks[checks.index('def unity_header('):checks.index('def bundle_name(')]
    names = checks[checks.index('CORE = '):checks.index('FIELDS = ')]
    add('client_check.py', (f'import struct\nLOCAL_REVISIONS = ("{version}",)\n' + names + header).encode())
    for file in sorted((catalog/'DB_Data').iterdir()):
        if file.suffix in ('.json', '.csv') and file.name.startswith(('Android251_', 'SystemData_', 'Gear46.', 'DespairRules.', 'QuestIndex_')):
            add('DB_Data/' + file.name, file.read_bytes())
    with zipfile.ZipFile(catalog/'SystemData_Inventory.zip') as z:
        add('DB_Data/SystemData_InventorySlot.csv', z.read('Assets/TextAssets/SystemData_InventorySlot.txt'))
    for name in ('ItemBonus.csv', 'BonusPassiveUpgrade.txt', 'Transcendence.txt', 'PresetSlot.txt', 'Recipe.csv'):
        path = 'inventorydata/SystemData_' + name
        add(path, (catalog/path).read_bytes())
    dungeon = 'DaungenFiles/SystemData_Dungeon/Assets/TextAssets/SystemData_Dungeon.txt'
    add(dungeon, (catalog/dungeon).read_bytes())
    add('patch/Android/251/0/bundle_version.txt', version.encode())
    bundles = {}
    # Old previews use the original expedition table. The release must ship its tuned Quarry.
    scope = {}
    exec(entries['client_check.py'], scope)
    for name in (*scope['CORE'], *scope['MODES'], 'localize.fallback'):
        path = patch/version/name
        if not path.is_file() and name == 'expedition.10birds' and int(version) < 81:
            path = catalog/'Bundles/Android/251/251'/name
        data = path.read_bytes()
        if not scope['unity_header'](data[:128], len(data)):
            raise ValueError('Invalid asset bundle ' + name)
        bundles[name] = len(data)
        add('patch/Android/251/' + version + '/' + name, data)
    output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = output.with_name(output.name + '.writing')
    with zipfile.ZipFile(temp, 'w', compression=zipfile.ZIP_DEFLATED) as zipout:
        for name, data in sorted(entries.items()):
            entry = zipfile.ZipInfo(name)
            entry.external_attr = 0o600 << 16
            zipout.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    temp.replace(output)
    print('Revision', version, len(bundles), 'bundles', len(entries), 'files', len(output.read_bytes()), 'bytes', hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('catalog', type=Path, help='Baked revision 106 root')
    p.add_argument('--preview', action='store_true', help='Use revision 48 data for an internal boot test only')
    p.add_argument('--out', type=Path)
    args = p.parse_args()
    make(args.catalog, args.out or (HERE/'preview/ire-data.zip' if args.preview else OUT), args.preview)
