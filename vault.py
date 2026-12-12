import sqlite3, json
from contextlib import contextmanager
DEFAULT=[["draft","review","author"],["review","approved","reviewer"],["review","draft","reviewer"],["approved","archived","admin"]]
class Vault:
    def __init__(self,path):
        self.path=path
        with self.db() as c:
            c.executescript("""CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY,title TEXT NOT NULL,state TEXT NOT NULL,version INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS versions(doc INTEGER,version INTEGER,body TEXT NOT NULL,PRIMARY KEY(doc,version));
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,doc INTEGER,actor TEXT,action TEXT,detail TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS config(id INTEGER PRIMARY KEY CHECK(id=1),rules TEXT NOT NULL);""")
            c.execute("INSERT OR IGNORE INTO config VALUES(1,?)",(json.dumps(DEFAULT),))
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path)
        c.row_factory=sqlite3.Row
        try:
            with c:
                yield c
        finally: c.close()
    def log(self,c,doc,actor,action,detail):
        c.execute("INSERT INTO audit(doc,actor,action,detail) VALUES(?,?,?,?)",(doc,actor,action,json.dumps(detail)))
    def create(self,title,body,actor,role):
        if role!="author": raise PermissionError("Author required")
        if not isinstance(title,str) or not title.strip() or not isinstance(body,str): raise ValueError("Invalid document")
        with self.db() as c:
            i=c.execute("INSERT INTO docs(title,state,version) VALUES(?,'draft',1)",(title,)).lastrowid
            c.execute("INSERT INTO versions VALUES(?,1,?)",(i,body))
            self.log(c,i,actor,"create",{"version":1})
            return i
    def revise(self,i,body,actor,role):
        if role!="author": raise PermissionError("Author required")
        if not isinstance(body,str): raise ValueError("Invalid body")
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            d=self.get(c,i)
            if d["state"]!="draft": raise ValueError("Only drafts editable")
            v=d["version"]+1
            c.execute("INSERT INTO versions VALUES(?,?,?)",(i,v,body))
            c.execute("UPDATE docs SET version=? WHERE id=?",(v,i))
            self.log(c,i,actor,"revise",{"version":v})
            return v
    def get(self,c,i):
        d=c.execute("SELECT * FROM docs WHERE id=?",(i,)).fetchone()
        if d is None: raise KeyError("Document not found")
        return d
    def move(self,i,target,actor,role):
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            d=self.get(c,i)
            rules=json.loads(c.execute("SELECT rules FROM config WHERE id=1").fetchone()[0])
            if [d["state"],target,role] not in rules: raise PermissionError("Transition denied")
            c.execute("UPDATE docs SET state=? WHERE id=?",(target,i))
            self.log(c,i,actor,"transition",{"from":d["state"],"to":target})
            return target
    def configure(self,rules,actor,role):
        if role!="admin": raise PermissionError("Admin required")
        states={"draft","review","approved","archived"}
        if not isinstance(rules,list) or not rules or any(not isinstance(r,list) or len(r)!=3 or r[0] not in states or r[1] not in states or r[2] not in {"author","reviewer","admin"} for r in rules): raise ValueError("Invalid workflow")
        with self.db() as c:
            c.execute("UPDATE config SET rules=? WHERE id=1",(json.dumps(rules),))
            self.log(c,None,actor,"configure",rules)
    def list(self):
        with self.db() as c: return [dict(r) for r in c.execute("SELECT * FROM docs ORDER BY id")]
    def history(self,i):
        with self.db() as c:
            self.get(c,i)
            return {"versions":[dict(r) for r in c.execute("SELECT * FROM versions WHERE doc=? ORDER BY version",(i,))],"audit":[dict(r) for r in c.execute("SELECT * FROM audit WHERE doc=? ORDER BY id",(i,))]}
