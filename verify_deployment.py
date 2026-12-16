"""Verify running BookFlow using standard-library HTTP; --docker verifies real containers."""
import argparse,datetime,hashlib,json,shutil,subprocess,sys
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError
ROOT=Path(__file__).resolve().parent

def run(*args):
 r=subprocess.run(args,cwd=ROOT,text=True,capture_output=True)
 if r.returncode: raise RuntimeError(f'{args!r}: {r.stderr.strip() or r.stdout.strip()}')
 return r.stdout

def check(base):
 checks=[]
 def get(path,expected=200):
  try:
   with urlopen(base+path,timeout=15) as r: status,body=r.status,r.read()
  except HTTPError as e: status,body=e.code,e.read()
  assert status==expected,(path,status,expected)
  checks.append({'path':path,'status':status})
  return json.loads(body) if path!='/' else body
 assert b'BookFlow' in get('/')
 assert get('/health')=={'status':'ok'}
 snapshot=json.loads((ROOT/'data/rgr3_snapshot.json').read_text(encoding='utf-8'))
 overview=get('/api/overview?as_of='+snapshot['as_of'])
 assert {k:overview[k] for k in snapshot['overview']}==snapshot['overview']
 assert {r['key'] for r in get('/api/reports')}==set(snapshot['reports'])
 schema=get('/openapi.json')
 for key,expected in snapshot['reports'].items():
  path='/api/reports/'+key
  assert path in schema['paths']
  result=get(path+'?as_of='+snapshot['as_of']+'&limit=1000')
  assert result['columns']==expected['columns'],key
  assert result['rows']==expected['rows'],key
  assert result['total']==len(expected['rows']),key
  assert result['synthetic'] is True
  assert get(path+'?limit=1&offset=1')['rows']==expected['rows'][1:2],key
 filtered=get('/api/reports/popular?q=Monte%20Cristo&limit=5')
 assert filtered['total']==1 and filtered['rows'][0]['id']==1184
 assert get('/api/quality')['checks']==snapshot['quality']
 get('/api/reports/popular?limit=0',422)
 get('/api/reports/popular?offset=-1',422)
 get('/api/reports/popular?as_of=invalid',422)
 get('/api/reports/unknown',404)
 return checks

def main():
 p=argparse.ArgumentParser();p.add_argument('--docker',action='store_true');p.add_argument('--base',default='http://127.0.0.1:8080');args=p.parse_args()
 result={'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'mode':'docker-compose' if args.docker else 'local-http','docker_verified':False,'status':'failed'}
 try:
  before=hashlib.sha256((ROOT/'data/bookflow.sqlite3').read_bytes()).hexdigest()
  if args.docker:
   if not shutil.which('docker'): raise RuntimeError('Docker CLI missing. Install/start Docker Desktop before checking.')
   result['compose_version']=run('docker','compose','version').strip()
   run('docker','compose','config','-q')
   result['startup']=run('docker','compose','up','--build','--wait','--wait-timeout','180')
   raw=run('docker','compose','ps','--all','--format','json')
   try: states=json.loads(raw)
   except json.JSONDecodeError: states=[json.loads(line) for line in raw.splitlines() if line.strip()]
   if isinstance(states,dict): states=[states]
   assert {'api','dashboard'}<={s.get('Service') for s in states if s.get('State')=='running'},'Both services must be running'
   result['services']=states
  result['http_checks']=check(args.base.rstrip('/'))
  after=hashlib.sha256((ROOT/'data/bookflow.sqlite3').read_bytes()).hexdigest()
  assert before==after,'Source database changed'
  result.update(database_sha256=after,status='passed',docker_verified=args.docker)
 except Exception as e: result['error']=str(e)
 output=ROOT/'results'/('compose-verification.json' if args.docker else 'local-api-verification.json');output.parent.mkdir(exist_ok=True);output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if result['status']=='passed' else 1
if __name__=='__main__':sys.exit(main())
