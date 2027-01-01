"""Compare the installed APK overlay with its tested logic and baked assets."""
import argparse
import ast
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile

root = Path(__file__).resolve().parent
signature = hashlib.sha256((root/'release/ire-data.zip').read_bytes()).hexdigest()


def verify(read):
    source = (root/'ire_offline.py').read_bytes()
    with ZipFile(io.BytesIO(read('assets/chaquopy/app.imy'))) as app:
        assert app.namelist() == ['ire_offline.py']
        assert app.read('ire_offline.py') == source
    data = read('assets/ire-data.zip')
    assert hashlib.sha256(data).hexdigest() == signature
    with ZipFile(io.BytesIO(data)) as catalog:
        assert not catalog.testzip()
        files = catalog.namelist()
        assert len(files) == len(set(files))
        assert all(not name.startswith(('tests/','tools/','frontend/','admin','scripts/')) for name in files)
        assert not any(word in name.lower() for name in files for word in ('players.json','.pem','.jks','.key','secret','admin','debug','.pyc','__pycache__'))
        assert not any(name.startswith('patch/') and not name.startswith(('patch/Android/251/0/', 'patch/Android/251/106/')) for name in files)
        assert 'expansion/campaign_batch.py' not in files
        for name in files:
            raw = catalog.read(name)
            if name.endswith('.py'):
                tree = ast.parse(raw, feature_version=(3, 11))
                for node in ast.walk(tree):
                    modules = []
                    if isinstance(node, ast.ImportFrom):
                        modules = [node.module or '']
                    elif isinstance(node, ast.Import):
                        modules = [i.name for i in node.names]
                    assert not (set(modules) & {'requests','socket','urllib.request','http.client','admin_handler','subprocess'}), name
                assert not any(word in raw for word in (b'IRE_TEST_UNLIMITED', b'PracticeHP', b'/admin/', b'/local-shop', b'campaign_batch'))
                # The exclusion range for ordinary boxes starts at 3150000 to exclude
                # the entire custom socket stone family. It grants nothing.
                if b'3150000' in raw:
                    assert name == 'WorldUtilities/item_handler_boxes.py'
                    assert raw.count(b'3150000') == raw.count(b'3150000 <= idx < 3151000') == 1
            if name.endswith(('.csv','.json','.txt')):
                assert b'3150000' not in raw and b'PracticeHP' not in raw, name
    print('verified', signature, len(files), 'entries')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('paths',type=Path,nargs='+')
    for path in parser.parse_args().paths:
        if path.is_dir():
            verify(lambda name:(path/name).read_bytes())
        else:
            with ZipFile(path) as apk:
                verify(apk.read)
