'use strict';
// Real Docker/HTTP verification using Node.js 22+, no npm packages.
const assert = require('node:assert/strict');
const {readFileSync, writeFileSync, mkdirSync} = require('node:fs');
const {createHash} = require('node:crypto');
const {spawnSync} = require('node:child_process');
const path = require('node:path');
const root = __dirname;
const hash = () => createHash('sha256').update(readFileSync(path.join(root,'data','bookflow.sqlite3'))).digest('hex');
const readJSON = file => JSON.parse(readFileSync(path.join(root,file),'utf8'));
function docker(...args) {
  console.log('docker ' + args.join(' '));
  const r = spawnSync('docker',args,{cwd:root,encoding:'utf8',windowsHide:true,timeout:720000,maxBuffer:16*1024*1024});
  if (r.error) throw r.error;
  if (r.status !== 0) throw new Error((r.stderr || r.stdout || 'Docker command failed').trim());
  return r.stdout;
}
async function verify(base, result) {
  const snapshot = readJSON('data/rgr3_snapshot.json');
  async function get(route, expected = 200) {
    const response = await fetch(base+route,{signal:AbortSignal.timeout(15000)});
    const body = await response.text();
    result.http_checks.push({path:route,status:response.status});
    assert.equal(response.status,expected,route);
    console.log('HTTP '+response.status+' '+route);
    return route==='/'?body:JSON.parse(body);
  }
  assert.match(await get('/'),/BookFlow/);
  assert.deepEqual(await get('/health'),{status:'ok'});
  const overview = await get('/api/overview?as_of='+snapshot.as_of);
  assert.deepEqual(Object.fromEntries(Object.keys(snapshot.overview).map(k=>[k,overview[k]])),snapshot.overview);
  assert.deepEqual((await get('/api/reports')).map(x=>x.key).sort(),Object.keys(snapshot.reports).sort());
  const schema = await get('/openapi.json');
  for (const [key, expected] of Object.entries(snapshot.reports)) {
    const route='/api/reports/'+key;
    assert.ok(schema.paths[route],route);
    const actual=await get(route+'?as_of='+snapshot.as_of+'&limit=1000');
    assert.deepEqual(actual.columns,expected.columns,key+' columns');
    assert.deepEqual(actual.rows,expected.rows,key+' rows');
    assert.equal(actual.total,expected.rows.length,key+' total');
    assert.equal(actual.synthetic,true,key+' data origin');
    assert.deepEqual((await get(route+'?limit=1&offset=1')).rows,expected.rows.slice(1,2),key+' pagination');
  }
  const filtered=await get('/api/reports/popular?q=Monte%20Cristo&limit=5');
  assert.equal(filtered.total,1);
  assert.equal(filtered.rows[0].id,1184);
  assert.deepEqual((await get('/api/quality')).checks,snapshot.quality);
  await get('/api/reports/popular?limit=0',422);
  await get('/api/reports/popular?offset=-1',422);
  await get('/api/reports/popular?as_of=invalid',422);
  await get('/api/reports/unknown',404);
  assert.equal(result.http_checks.length,31);
}
async function main() {
  const arg = process.argv.slice(2);
  if (arg.length && !(arg.length===2 && arg[0]==='--local')) throw new Error('Usage: node verify_compose.cjs [--local http://127.0.0.1:8080]');
  const local=arg[0]==='--local';
  const result={checked_at_utc:new Date().toISOString(),mode:local?'local-http':'docker-compose',docker_verified:false,status:'failed',http_checks:[]};
  const file=path.join(root,'results',local?'node-local-verification.json':'compose-verification.json');
  try {
    const before=hash();
    if (!local) {
      result.compose_version=docker('compose','version').trim();
      docker('info','--format','{{.ServerVersion}}');
      docker('compose','config','-q');
      result.startup=docker('compose','up','--build','--wait','--wait-timeout','180');
      const raw=docker('compose','ps','--all','--format','json');
      let states;
      try { states=JSON.parse(raw); }
      catch { states=raw.trim().split(/\r?\n/).filter(Boolean).map(line=>JSON.parse(line)); }
      if (!Array.isArray(states)) states=[states];
      result.services=states;
      for (const name of ['api','dashboard']) {
        assert.ok(states.some(s=>s.Service===name&&s.State==='running'),name+' not running');
      }
    }
    await verify((local?arg[1]:'http://127.0.0.1:8080').replace(/\/$/,''),result);
    const after=hash();
    assert.equal(before,after,'Source database changed');
    Object.assign(result,{database_sha256:after,status:'passed',docker_verified:!local});
  } catch(e) { result.error=e.message; }
  mkdirSync(path.dirname(file),{recursive:true});
  writeFileSync(file,JSON.stringify(result,null,2)+'\n','utf8');
  console.log(JSON.stringify(result,null,2));
  console.log('Results: '+file);
  process.exitCode=result.status==='passed'?0:1;
}
main().catch(e=>{console.error(e);process.exitCode=1;});
