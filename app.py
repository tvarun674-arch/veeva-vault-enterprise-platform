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
PAGE="""<!doctype html><meta charset=utf-8><title>Life Sciences Vault</title><style>body{font:16px system-ui;max-width:850px;margin:40px auto;padding:20px;background:#f2f5fa}input,textarea,select,button{padding:10px;margin:6px;max-width:95%}textarea,pre{width:95%;background:white}pre{white-space:pre-wrap;padding:15px}</style><h1>Life Sciences Document Vault</h1><p>Educational prototype. Synthetic documents only.</p><input id="token" type="password" placeholder="Role API token"><select id="method"><option>GET</option><option>POST</option></select><input id="path" value="/documents"><textarea id="payload" rows="8">{"title":"Sample SOP","body":"Synthetic procedure"}</textarea><button id="run">Execute request</button><p>Endpoints: GET /documents or /documents/1; POST /documents, /documents/1/revise, /documents/1/transition, /workflow.</p><pre id="output"></pre><script>document.getElementById('run').onclick=async()=>{try{const method=document.getElementById('method').value;const r=await fetch(document.getElementById('path').value,{method,headers:{Authorization:'Bearer '+document.getElementById('token').value,'Content-Type':'application/json'},...(method==='POST'?{body:document.getElementById('payload').value}:{})});document.getElementById('output').textContent=r.status+' '+JSON.stringify(await r.json(),null,2)}catch(e){document.getElementById('output').textContent=String(e)}};</script>"""
if __name__=="__main__":
    tokens={r:os.environ.get(r.upper()+"_TOKEN","") for r in ("author","reviewer","admin")}
    if not all(tokens.values()) or len(set(tokens.values()))!=3: raise SystemExit("Set three distinct role tokens")
    ThreadingHTTPServer(("127.0.0.1",8000),handler(Vault(os.environ.get("APP_DB","vault.db")),tokens)).serve_forever()
