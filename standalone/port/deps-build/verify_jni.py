"""Check the ABI of every native declaration against the signed runtime release."""
from pathlib import Path
import struct,zipfile,re,hashlib
root=Path(__file__).resolve().parent
def read(data):
 assert data[:4]==b'dex\n'
 def at(offset,fmt='I'):
  ret=struct.unpack_from('<'+fmt,data,offset)
  return ret[0] if len(ret)==1 else ret
 def seq(start):
  while start<len(data):
   n=shift=0
   while True:
    b=data[start];start+=1
    n|=(b&127)<<shift
    if b<128:break
    shift+=7
   yield n
 def string(start):
  while data[start]&128:start+=1
  return data[start+1:data.index(0,start)].decode('utf8','replace')
 nstrings,strpos,ntypes,typepos,nprotos,ppos,nf,fpos,nmethods,mpos,nclasses,cpos=at(56,'12I')
 ss=[string(at(strpos+i*4)) for i in range(nstrings)]
 ts=[ss[at(typepos+i*4)] for i in range(ntypes)]
 def proto(idx):
  _,ret,p=at(ppos+idx*12,'3I')
  args=''.join(ts[at(p+4+j*2,'H')] for j in range(at(p))) if p else ''
  return '('+args+')'+ts[ret]
 def method(idx):
  c,pid,n=at(mpos+idx*8,'HHI')
  return ts[c],ss[n],proto(pid)
 natives=set()
 for i in range(nclasses):
  o=cpos+i*32
  cn=ts[at(o)]
  if not cn.startswith('Ldev/armbat/'): continue
  offset=at(o+24)
  if not offset: continue
  stream=seq(offset); sf,inf,dm,vm=[next(stream) for k in range(4)]
  for k in range(2*(sf+inf)):next(stream)
  for count in (dm,vm):
   cur=0
   for k in range(count):
    idx,fl,code=[next(stream) for n in range(3)]
    cur+=idx
    if fl&0x100: natives.add(method(cur))
 return natives
with zipfile.ZipFile(root/'armbat.apk') as z:
 orig=set().union(*(read(z.read(n)) for n in z.namelist() if re.match('classes[0-9]*[.]dex$',n)))
mine=set().union(*(read(f.read_bytes()) for f in (root.parent/'host/build/dex').glob('classes*.dex')))
exports=set((root/'jni.txt').read_text().splitlines())
assert mine and not mine-orig,mine-orig
def key(m):return 'Java_'+m[0][1:-1].replace('/','_')+'_'+m[1]
assert set(map(key,mine))<=exports
print('matched declarations',len(mine),'release',len(orig),'excluded',','.join(k[1] for k in sorted(orig-mine)))
assert not any(m[1] in ('silence','readMemory') for m in mine)
b=(root/'runtime/lib/arm64-v8a/libarmbat_jni.so').read_bytes()
offsets=[m.start() for m in re.finditer(b'\x7fELF\x01\x01',b)]
for line in (root.parent/'armbat-master/runtime/sysroot/CHECKSUMS.txt').read_text().splitlines():
 sha,length,name=line.strip().split()
 ok=[o for o in offsets if hashlib.sha1(b[o:o+int(length)]).hexdigest()==sha]
 assert len(ok)==1,(name,ok)
 print('embedded sysroot',name,ok)
