from pathlib import Path
import concurrent.futures as cf,subprocess,hashlib
root='https://repo.maven.apache.org/maven2/com/chaquo/python'
deps=Path(__file__).resolve().parent/'deps'
version='17.2.0'
python='3.11.17-0'
abis=('x86','armeabi-v7a','arm64-v8a')
def packages():
 for name in ['chaquopy_java','gradle']:
  yield ('runtime/' if name=='chaquopy_java' else '')+f'{name}/{version}/{name}-{version}-sources.jar'
 yield f'runtime/chaquopy_java/{version}/chaquopy_java-{version}.jar'
 yield f'runtime/bootstrap/{version}/bootstrap-{version}-3.11.imy'
 for abi in abis:
  for name in ['chaquopy','libchaquopy_java']:
   yield f'runtime/{name}/{version}/{name}-{version}-3.11-{abi}.so'
 for abi in (*abis,'stdlib-pyc'):
  yield f'target/{python}/target-{python}-{abi}.zip'
def curl(url):
 return subprocess.check_output(['curl','-fSsL','--retry','2','--max-time','70',url])
def acquire(it):
 url=root+'/'+it
 out=deps/it.split('/')[-1]
 try:
  b=out.read_bytes() if out.exists() else curl(url)
  assert hashlib.sha1(b).hexdigest()==curl(url+'.sha1').decode().split()[0]
  sha=hashlib.sha256(b).hexdigest()
  out.write_bytes(b)
  print(out.name,len(b),sha,flush=True)
  return sha+'  '+out.name
 except Exception as err:print('failed',url,str(err),flush=True);return None
if __name__=='__main__':
 deps.mkdir(exist_ok=True)
 with cf.ThreadPoolExecutor(7)as pool:results=list(pool.map(acquire,packages()))
 assert all(results)
 assert sorted(results) == sorted((deps/'SHA256SUMS').read_text().splitlines()), 'Unexpected Chaquopy artifacts'
