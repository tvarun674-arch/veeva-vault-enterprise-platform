import os, json, hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from vault import Vault
def handler(vault,tokens):
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,data,kind="application/json"):
            self.send_response(status)
            self.send_header("Content-Type",kind)
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write((json.dumps(data) if kind=="application/json" else data).encode())
        def dispatch(self):
            try:
                if self.path=="/" and self.command=="GET":
                    return self.reply(200,PAGE,"text/html; charset=utf-8")
                token=self.headers.get("Authorization","").removeprefix("Bearer ")
                role=next((r for r,t in tokens.items() if t and hmac.compare_digest(t,token)),None)
                if not role: return self.reply(401,{"error":"Authentication required"})
                parts=self.path.strip("/").split("/")
                if self.command=="GET":
                    if parts==["documents"]: return self.reply(200,vault.list())
                    if len(parts)==2 and parts[0]=="documents": return self.reply(200,vault.history(int(parts[1])))
                if self.command=="POST":
                    size=int(self.headers.get("Content-Length","0"))
                    if not 0<size<=1000000: raise ValueError("Invalid request size")
                    d=json.loads(self.rfile.read(size))
                    if parts==["documents"]: return self.reply(201,{"id":vault.create(d["title"],d["body"],role,role)})
                    if parts==["workflow"]: vault.configure(d["rules"],role,role); return self.reply(200,{"saved":True})
                    if len(parts)==3 and parts[0]=="documents":
                        i=int(parts[1])
                        if parts[2]=="revise": return self.reply(200,{"version":vault.revise(i,d["body"],role,role)})
                        if parts[2]=="transition": return self.reply(200,{"state":vault.move(i,d["target"],role,role)})
                self.reply(404,{"error":"Unknown endpoint"})
            except PermissionError as e: self.reply(403,{"error":str(e)})
            except (ValueError,TypeError,KeyError) as e: self.reply(400,{"error":str(e)})
        do_GET=dispatch
        do_POST=dispatch
    return Handler
PAGE="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Life Sciences Vault</title><style>body{font:15px system-ui;background:#eef2f7;color:#172b45;margin:0}header{background:#173452;color:white;padding:24px}main{max-width:1100px;margin:auto;padding:24px}section{background:white;padding:20px;margin-bottom:18px;border-radius:10px}input,textarea,select,button{font:inherit;padding:9px;margin:5px;max-width:95%}button{background:#176b78;color:white;border:0;border-radius:5px;cursor:pointer}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:10px;border-bottom:1px solid #ddd}pre{white-space:pre-wrap;overflow-wrap:anywhere}textarea{width:90%}</style><header><h1>Life Sciences Vault</h1>Document control • Educational prototype</header><main><section><input id=token type=password placeholder="Role API token"><button onclick="load()">Connect / refresh</button><span id=status></span></section><section><h2>Document inventory</h2><p id=metrics></p><table><thead><tr><th>ID</th><th>Title</th><th>State</th><th>Version</th></tr></thead><tbody id=rows></tbody></table></section><section><h2>Create or revise document</h2><input id=title placeholder="Document title"><input id=doc type=number min=1 placeholder="Document ID"><textarea id=body placeholder="Document content"></textarea><button onclick="act('/documents',{title:val('title'),body:val('body')})">Create</button><button onclick="act('/documents/'+val('doc')+'/revise',{body:val('body')})">Revise</button><select id=target><option>review</option><option>approved</option><option>draft</option><option>archived</option></select><button onclick="act('/documents/'+val('doc')+'/transition',{target:val('target')})">Transition</button><button onclick="historyView()">History</button></section><section><h2>Workflow configuration</h2><textarea id=rules rows=4>[["draft","review","author"],["review","approved","reviewer"],["review","draft","reviewer"],["approved","archived","admin"]]</textarea><button onclick="configure()">Save rules (admin)</button></section><section><h2>Operation result / audit history</h2><pre id=output></pre></section></main><script>const el=id=>document.getElementById(id),val=id=>el(id).value;async function api(path,data){const r=await fetch(path,{method:data===undefined?'GET':'POST',headers:{Authorization:'Bearer '+val('token'),'Content-Type':'application/json'},...(data===undefined?{}:{body:JSON.stringify(data)})});const j=await r.json();if(!r.ok)throw Error(r.status+' '+JSON.stringify(j));return j}function show(x){el('output').textContent=JSON.stringify(x,null,2)}async function load(){try{const d=await api('/documents');el('rows').replaceChildren();for(const item of d){const tr=document.createElement('tr');for(const k of ['id','title','state','version']){const td=document.createElement('td');td.textContent=item[k];tr.append(td)}tr.onclick=()=>{el('doc').value=item.id;historyView()};el('rows').append(tr)}el('metrics').textContent=d.length+' documents | '+d.filter(x=>x.state==='approved').length+' approved';el('status').textContent='Connected'}catch(e){el('status').textContent=e.message}}async function act(p,d){try{show(await api(p,d));await load()}catch(e){show(e.message)}}async function historyView(){try{show(await api('/documents/'+val('doc')))}catch(e){show(e.message)}}function configure(){try{act('/workflow',{rules:JSON.parse(val('rules'))})}catch(e){show(e.message)}}</script>"""
if __name__=="__main__":
    tokens={r:os.environ.get(r.upper()+"_TOKEN","") for r in ("author","reviewer","admin")}
    if not all(tokens.values()) or len(set(tokens.values()))!=3: raise SystemExit("Set three distinct role tokens")
    ThreadingHTTPServer((os.environ.get("HOST","127.0.0.1"),int(os.environ.get("PORT","8000"))),handler(Vault(os.environ.get("APP_DB","vault.db")),tokens)).serve_forever()
