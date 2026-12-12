import unittest,tempfile,os,threading,json,urllib.request,urllib.error
from http.server import ThreadingHTTPServer
from vault import Vault
from app import handler
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.v=Vault(os.path.join(self.tmp.name,"db"))
    def tearDown(self): self.tmp.cleanup()
    def test_lifecycle(self):
        i=self.v.create("SOP","v1","a","author")
        self.assertEqual(self.v.revise(i,"v2","a","author"),2)
        with self.assertRaises(PermissionError): self.v.move(i,"approved","a","author")
        self.v.move(i,"review","a","author")
        with self.assertRaises(ValueError): self.v.revise(i,"v3","a","author")
        self.v.move(i,"approved","r","reviewer")
        h=self.v.history(i)
        self.assertEqual(len(h["versions"]),2)
        self.assertEqual(len(h["audit"]),4)
        self.assertEqual(Vault(self.v.path).list()[0]["state"],"approved")
    def test_configuration(self):
        with self.assertRaises(PermissionError): self.v.configure([],"a","author")
        self.v.configure([["draft","archived","admin"]],"admin","admin")
        i=self.v.create("SOP","body","a","author")
        self.assertEqual(self.v.move(i,"archived","admin","admin"),"archived")
    def test_http(self):
        s=ThreadingHTTPServer(("127.0.0.1",0),handler(self.v,{"author":"a","reviewer":"r","admin":"z"}))
        t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
        base="http://127.0.0.1:"+str(s.server_port)
        def call(path,token="",data=None):
            req=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
            try:
                with urllib.request.urlopen(req,timeout=3) as res: return res.status,res.read()
            except urllib.error.HTTPError as e: return e.code,e.read()
        try:
            self.assertEqual(call("/")[0],200)
            self.assertEqual(call("/documents")[0],401)
            self.assertEqual(call("/documents","r",{"title":"SOP","body":"x"})[0],403)
            self.assertEqual(call("/documents","a",{"title":"SOP","body":"x"})[0],201)
            self.assertEqual(len(json.loads(call("/documents","a")[1])),1)
        finally: s.shutdown();s.server_close();t.join()
