"""Build and sign an offline Android 9 test package from the player's own client."""
import base64,datetime,hashlib,sys,struct,os
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED,ZIP_STORED
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes,serialization as ser
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs7

def signer(location):
    location.mkdir(exist_ok=True,parents=True,mode=0o700)
    keyfile=location/'player.pem'
    certfile=location/'player.crt'
    if keyfile.exists():
        return ser.load_pem_private_key(keyfile.read_bytes(),password=None),x509.load_pem_x509_certificate(certfile.read_bytes())
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    n=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'Private Android Solo Edition')])
    cert=x509.CertificateBuilder().subject_name(n).issuer_name(n).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(datetime.datetime(2020,1,1)).not_valid_after(datetime.datetime(2055,1,1)).sign(key,hashes.SHA256())
    with keyfile.open('xb') as f:
        os.fchmod(f.fileno(),0o600)
        f.write(key.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption()))
    certfile.write_bytes(cert.public_bytes(ser.Encoding.PEM))
    return key,cert

def digest(d):
    return base64.b64encode(hashlib.sha256(d).digest())

def section(name,data):
    line=b'Name: '+name.encode('utf-8')
    lines=[line[:70]]
    while len(line)>70:
        line=b' '+line[70:]
        lines.append(line[:70])
    return b'\r\n'.join(lines)+b'\r\nSHA-256-Digest: '+digest(data)+b'\r\n\r\n'

def write(src,dirkey,stage,dst):
    key,cert=signer(dirkey)
    with ZipFile(src) as inp,ZipFile(dst,'w',allowZip64=False)as out:
        manifest=b'Manifest-Version: 1.0\r\nCreated-By: Local Solo\r\n\r\n'
        sig=b''
        extra={'assets/bin/Data/Managed/'+f.name:f.read_bytes() for f in stage.glob('*.dll') if f.name in ('Assembly-CSharp.dll','IreExpansion.dll')}
        def add(name,raw,method):
            nonlocal manifest,sig
            zi=ZipInfo(name,(2026,12,12,1,0,0))
            zi.compress_type=method
            if method==ZIP_STORED:
                delta=(-(out.fp.tell()+30+len(name.encode())))%4
                if delta: zi.extra=struct.pack('<HH',0xbeef,delta)+bytes(delta)
            out.writestr(zi,raw)
            part=section(name,raw)
            manifest+=part
            sig+=section(name,part)
        for ent in inp.infolist():
            name=ent.filename
            if name.startswith('META-INF/') or ent.is_dir(): continue
            add(name,extra.pop(name) if name in extra else inp.read(ent),ent.compress_type)
        for name,raw in extra.items():add(name,raw,ZIP_DEFLATED)
        sig=b'Signature-Version: 1.0\r\nSHA-256-Digest-Manifest: '+digest(manifest)+b'\r\n\r\n'+sig
        certsig=pkcs7.PKCS7SignatureBuilder().set_data(sig).add_signer(cert,key,hashes.SHA256()).sign(ser.Encoding.DER,[pkcs7.PKCS7Options.DetachedSignature,pkcs7.PKCS7Options.Binary,pkcs7.PKCS7Options.NoAttributes])
        for name,data in [('MANIFEST.MF',manifest),('PLAY.SF',sig),('PLAY.RSA',certsig)]:
            out.writestr('META-INF/'+name,data,compress_type=ZIP_DEFLATED)
    with ZipFile(dst)as z:assert z.testzip()is None
    print('Local signing complete',hashlib.sha256(dst.read_bytes()).hexdigest())
if __name__=='__main__':write(*map(Path,sys.argv[1:]))
