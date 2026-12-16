"""Real TCP HTTP requests against an already running local Uvicorn server."""
import json
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError
import socket, threading, time
import uvicorn
from app.main import app
sock=socket.socket();sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
server=uvicorn.Server(uvicorn.Config(app, log_level="error"))
thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True);thread.start()
deadline=time.monotonic()+5
while not server.started:
    if time.monotonic()>deadline:raise RuntimeError("Server did not start")
    time.sleep(0.01)
paths=[('/',200),('/health',200),('/api/overview',200),('/api/reports',200),('/api/reports/popular?q=Monte%20Cristo',200),('/api/reports/overdue?limit=2',200),('/api/quality',200),('/openapi.json',200),('/api/reports/popular?limit=0',422),('/api/reports/unknown',404)]
for path,expected in paths:
    try:
        with urlopen('http://127.0.0.1:'+str(port)+path, timeout=5) as r:status=r.status;payload=r.read()
    except HTTPError as e:status=e.code;payload=e.read()
    assert status==expected,(path,status)
    print('PASS',status,path)
    if path=='/api/overview':Path('results/overview_http.json').write_bytes(payload)
print('PASSED: 10 real HTTP checks on 2026-12-10; local Uvicorn, not Docker.')

server.should_exit=True
thread.join(timeout=3)
assert not thread.is_alive()
