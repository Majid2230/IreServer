"""Stage the pinned open-source host inputs only. Retain notices for packaging."""
import hashlib
from pathlib import Path
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
SHA = '2ca9fbd60a58bf358d705dccea7377bdeb2b20bb'
TGZ = HERE/'deps-build/pinned.tar.gz'
SOURCE = HERE/'armbat-master'
if not TGZ.is_file():
    tmp = TGZ.with_suffix('.part')
    subprocess.run(['curl','-fsSL','--retry','2','-o',tmp,
                    'https://codeload.github.com/dima-xd/armbat/tar.gz/'+SHA], check=True)
    tmp.replace(TGZ)
if hashlib.sha256(TGZ.read_bytes()).hexdigest() != '94338f6a20ba83e51b4b595a098ad31ec4c9d57190f6ea6325bc04ec3b9b348e':
    raise SystemExit('Armbat source archive digest changed')
with tarfile.open(TGZ) as tar:
    assert tar.pax_headers['comment'] == SHA
    for member in tar:
        if not member.isfile():
            continue
        name = member.name.removeprefix('armbat-'+SHA+'/')
        if name not in ('LICENSE', 'NOTICE', 'runtime/sysroot/CHECKSUMS.txt', 'runtime/sysroot/NOTICE') and not (
            name.startswith(('app/src/main/java/dev/armbat/', 'app/stubs/')) and name.endswith(('.kt','.java'))
        ):
            continue
        assert '..' not in Path(name).parts and not Path(name).is_absolute()
        dest = SOURCE/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(tar.extractfile(member).read())
print('Staged Armbat host source at', SHA)
