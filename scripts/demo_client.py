"""Minimal local MCP-compatible demonstrator using the official SDK ClientSession.

The browser sends requests only to loopback. Every request opens a real stdio MCP
session; no mocked responses or LLM/API keys. For development demonstrations only.
"""
from __future__ import annotations
import argparse
import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parents[1]

async def query(repo: Path, request: dict) -> dict:
    params=StdioServerParameters(command=sys.executable,args=['-m','reposentinel.server'],cwd=ROOT,env={**os.environ,'REPOSENTINEL_REPO':str(repo)})
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write) as client:
            init=await client.initialize()
            if request.get('action')=='discover':
                tools=await client.list_tools()
                resources=await client.list_resources()
                prompts=await client.list_prompts()
                return {'server':init.serverInfo.model_dump(mode='json'),'protocol':init.protocolVersion,'tools':[t.model_dump(mode='json',exclude_none=True) for t in tools.tools],'resources':[r.model_dump(mode='json',exclude_none=True) for r in resources.resources],'prompts':[p.model_dump(mode='json',exclude_none=True) for p in prompts.prompts]}
            if request.get('action')=='call':
                name=request.get('name'); args=request.get('arguments',{})
                if not isinstance(name,str) or not isinstance(args,dict):
                    raise ValueError('Name and JSON object arguments are required.')
                result=await client.call_tool(name,args)
                return result.model_dump(mode='json',exclude_none=True)
            raise ValueError('Unknown action')

HTML='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>RepoSentinel • MCP Demo Client</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0d1524;color:#e6edf8;font:15px system-ui,sans-serif}header{background:#121f33;padding:22px 32px;border-bottom:1px solid #31435d;display:flex;align-items:center;justify-content:space-between}h1{font-size:25px;margin:0}header p{margin:5px 0 0;color:#aebed4}.status{padding:8px 12px;border:1px solid #506178;border-radius:30px}main{max-width:1400px;margin:auto;padding:24px 32px;display:grid;grid-template-columns:360px 1fr;gap:20px}.panel{background:#152238;border:1px solid #31435d;border-radius:12px;padding:18px;min-width:0}h2{font-size:18px;margin:0 0 15px}button,select,textarea{font:inherit;color:inherit;background:#0d1524;border:1px solid #506178;border-radius:7px;padding:10px;width:100%}button{background:#2b60b2;cursor:pointer;font-weight:600;border:none;margin:12px 0}button:disabled{opacity:.5;cursor:default}textarea{font:13px monospace;min-height:100px;resize:vertical}label{display:block;font-size:13px;color:#b8c8de;margin:12px 0 5px}pre{color:#d6e7fb;white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.55 monospace;margin:0;max-height:650px;overflow:auto}.tool-list{display:grid;gap:6px;margin-top:10px}.tool{background:#1c3048;padding:7px 9px;border-radius:5px;font:13px monospace;color:#add7fc}.muted{color:#a9bcd3;font-size:13px;line-height:1.5}.headline{font-size:13px;color:#7ee2a3;margin-bottom:8px}.error{color:#ffb1b1}#result{padding:15px;background:#0d1524;border-radius:8px;min-height:350px}.counts{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0 15px}.counts span{background:#263d58;border-radius:5px;padding:6px 8px;font-size:12px}footer{max-width:1400px;margin:auto;padding:0 32px 20px;color:#a9bcd3;font-size:12px}@media(max-width:850px){main{grid-template-columns:1fr}}
</style><header><div><h1>RepoSentinel <span style="color:#91c5ff">MCP</span></h1><p>Local SDK-based protocol demonstrator</p></div><div class="status" id="status">Not connected</div></header><main><section class="panel"><h2>Server capabilities</h2><button id="discover">Connect &amp; discover</button><div id="counts" class="counts"></div><div id="tools" class="tool-list"></div><p class="muted" id="protocol">Connect to the real stdio server to discover tools, resources and prompts.</p><hr style="border:0;border-top:1px solid #31435d"><h2>Execute a tool</h2><label for="tool">MCP tool</label><select id="tool" disabled></select><label for="args">Arguments (JSON)</label><textarea id="args">{}</textarea><button id="call" disabled>Call tool</button><p id="describe" class="muted"></p></section><section class="panel"><h2 id="resultTitle">Protocol response</h2><div id="result"><div id="headline" class="headline">Waiting for connection</div><pre id="output">No request has been sent.</pre></div></section></main><footer>Real MCP ClientSession → JSON-RPC over stdio → RepoSentinel server. Read-only analysis. No LLM or cloud service required.</footer>
<script>
const el=id=>document.getElementById(id);let discovered=[];
async function send(body){let r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});let j=await r.json();if(!r.ok)throw Error(j.error||'Request failed');return j;}
function output(title,value,ok=true){el('resultTitle').textContent=title;el('headline').textContent=ok?'Actual MCP response':'MCP error response';el('headline').className='headline'+(ok?'':' error');el('output').textContent=JSON.stringify(value,null,2);}
function choose(){let t=discovered.find(x=>x.name===el('tool').value);el('describe').textContent=t?.description||'';el('args').value=t?.name==='analyze_change_impact'?JSON.stringify({path:'shop/auth.py'},null,2):'{}';}
el('tool').onchange=choose;
el('discover').onclick=async()=>{el('discover').disabled=true;try{let j=await send({action:'discover'});discovered=j.tools;el('status').textContent='MCP initialized';el('status').style.color='#7ee2a3';el('counts').replaceChildren(...[`${j.tools.length} tools`,`${j.resources.length} resources`,`${j.prompts.length} prompts`].map(x=>{let s=document.createElement('span');s.textContent=x;return s}));el('protocol').textContent=`Server: ${j.server.name} · Protocol ${j.protocol}`;el('tools').replaceChildren(...j.tools.map(x=>{let d=document.createElement('div');d.className='tool';d.textContent=x.name;return d}));el('tool').replaceChildren(...j.tools.map(x=>new Option(x.name,x.name)));el('tool').disabled=false;el('call').disabled=false;choose();output('Capability discovery',{server:j.server,protocol:j.protocol,tools:j.tools.map(t=>({name:t.name,description:t.description})),resources:j.resources.map(r=>r.uri),prompts:j.prompts.map(p=>p.name)});}catch(e){output('Connection failed',{error:e.message},false)}finally{el('discover').disabled=false}};
el('call').onclick=async()=>{el('call').disabled=true;try{let j=await send({action:'call',name:el('tool').value,arguments:JSON.parse(el('args').value)});output(el('tool').value,j.structuredContent??j.content,!j.isError)}catch(e){output('Request failed',{error:e.message},false)}finally{el('call').disabled=false}};
</script></html>'''

class Handler(BaseHTTPRequestHandler):
    def _send(self,status,value,content_type='application/json'):
        data=value.encode() if isinstance(value,str) else json.dumps(value).encode()
        self.send_response(status); self.send_header('Content-Type',content_type); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if self.path=='/': self._send(200,HTML,'text/html; charset=utf-8')
        else: self._send(404,{'error':'Not found'})
    def do_POST(self):
        if self.path!='/api': self._send(404,{'error':'Not found'});return
        # Reject cross-origin requests, including non-JSON requests.
        origin=self.headers.get('Origin')
        if origin and origin!=f'http://127.0.0.1:{self.server.server_port}': self._send(403,{'error':'Origin not allowed'});return
        if self.headers.get_content_type()!='application/json': self._send(415,{'error':'JSON required'});return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=32_768: raise ValueError('Invalid request size')
            request=json.loads(self.rfile.read(n))
            if not isinstance(request,dict): raise ValueError('JSON object required')
            result=asyncio.run(query(self.server.repo,request)); self._send(200,result)
        except (ValueError,TypeError,KeyError) as exc: self._send(400,{'error':str(exc)})
        except Exception: self._send(500,{'error':'MCP client session failed; check server stderr.'})

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--repo',required=True,type=Path);parser.add_argument('--port',type=int,default=8765);args=parser.parse_args()
    if not args.repo.is_dir(): parser.error('Repository directory does not exist')
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler);server.repo=args.repo.resolve()
    print(f'Open http://127.0.0.1:{args.port}',flush=True)
    server.serve_forever()
