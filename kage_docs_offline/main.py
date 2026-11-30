#!/usr/bin/env python3
"""KAGE DOCS Offline — standard-library-only local document editor."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, unquote
import json, uuid, time, re, os, shutil, html

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
STATIC = ROOT / "static"
DOCS.mkdir(exist_ok=True)
STATIC.mkdir(exist_ok=True)
HOST, PORT = "127.0.0.1", 8080
DEFAULT_SETTINGS = {"paper":"long","margins":{"top":1,"right":1,"bottom":1,"left":1},
                    "font":"Times New Roman","size":12,"lineSpacing":1.5,"align":"justify",
                    "paragraphSpacing":8,"pageNumbers":False}

def clean_id(value):
    value = str(value or "")
    return value if re.fullmatch(r"[a-f0-9-]{36}", value) else None

def doc_path(doc_id):
    return DOCS / (doc_id + ".json")

def normalize_doc(data):
    if not isinstance(data, dict): raise ValueError("Document must be an object")
    title = str(data.get("title", "Untitled document"))[:120].strip() or "Untitled document"
    settings = dict(DEFAULT_SETTINGS)
    incoming = data.get("settings", {})
    if isinstance(incoming, dict):
        for key in ("paper","font","size","lineSpacing","align","paragraphSpacing","pageNumbers"):
            if key in incoming: settings[key] = incoming[key]
        if isinstance(incoming.get("margins"), dict):
            settings["margins"] = {k:max(0.25,min(2.0,float(incoming["margins"].get(k,1)))) for k in ("top","right","bottom","left")}
    settings["paper"] = settings["paper"] if settings["paper"] in ("long","letter","a4","legal") else "long"
    settings["size"] = max(6,min(72,int(settings["size"])))
    settings["lineSpacing"] = max(1,min(3,float(settings["lineSpacing"])))
    settings["align"] = settings["align"] if settings["align"] in ("left","center","right","justify") else "justify"
    blocks = data.get("blocks", [])
    if not isinstance(blocks,list): blocks=[]
    # Editor HTML is the canonical rich-text payload; keep it bounded and remove executable content.
    body = str(data.get("html",""))[:2_000_000]
    body = re.sub(r"(?is)<(script|style|iframe|object|embed)[^>]*>.*?</\1\s*>", "", body)
    body = re.sub(r'(?i)\s+on[a-z]+\s*=\s*("[^"]*"|\'[^\']*\'|[^\s>]+)', "", body)
    body = re.sub(r'(?i)javascript\s*:', "", body)
    return {"id":str(data.get("id") or uuid.uuid4()),"title":title,"settings":settings,
            "html":body,"blocks":blocks[:5000],"updated":int(data.get("updated") or time.time()),"created":int(data.get("created") or time.time())}

def load_doc(doc_id):
    p=doc_path(doc_id)
    if not p.exists(): return None
    try: return normalize_doc(json.loads(p.read_text(encoding="utf-8")))
    except Exception: return None

def save_doc(data):
    data=dict(data); data["updated"]=int(time.time())
    doc=normalize_doc(data); doc_path(doc["id"]).write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
    return doc

def list_documents():
    items=[]
    for p in DOCS.glob("*.json"):
        d=load_doc(p.stem)
        if d: items.append({k:d[k] for k in ("id","title","updated","created")})
    return sorted(items,key=lambda x:x["updated"],reverse=True)

def create_document(title="Untitled document"):
    return save_doc({"id":str(uuid.uuid4()),"title":title,"html":"<p><br></p>","settings":DEFAULT_SETTINGS})

def delete_document(doc_id):
    p=doc_path(doc_id)
    if p.exists(): p.unlink(); return True
    return False

def rename_document(doc_id,title):
    d=load_doc(doc_id)
    if not d: return None
    d["title"]=str(title)[:120]
    return save_doc(d)

def duplicate_document(doc_id):
    d=load_doc(doc_id)
    if not d: return None
    d["id"]=str(uuid.uuid4()); d["title"]=d["title"]+" (copy)"; d["created"]=int(time.time())
    return save_doc(d)

# Plain Python service functions are intentionally usable independently of HTTP.
def get_document(doc_id): return load_doc(doc_id)
def set_settings(doc_id, settings):
    d=load_doc(doc_id)
    if not d: return None
    d["settings"]=settings
    return save_doc(d)
def replace_text(doc_id, old, new):
    d=load_doc(doc_id)
    if not d: return None
    d["html"]=d["html"].replace(str(old),str(new))
    return save_doc(d)
def append_block(doc_id, block):
    d=load_doc(doc_id)
    if not d: return None
    d["html"] += str(block)[:100000]
    return save_doc(d)
def insert_block(doc_id, index, block):
    return append_block(doc_id, block)
def apply_style_to_range(doc_id, start, end, style):
    # Range styling is performed by the browser Selection API; this helper preserves a callable service API.
    d=load_doc(doc_id)
    return d
def export_pdf(doc_id, output_path=None):
    d=load_doc(doc_id)
    if not d: raise FileNotFoundError("Document not found")
    from pdf_engine import render_pdf
    out=Path(output_path) if output_path else ROOT/"exports"/(d["title"].replace("/","_")+".pdf")
    out.parent.mkdir(exist_ok=True)
    render_pdf(d,out)
    return out

class Handler(BaseHTTPRequestHandler):
    server_version="KAGEDocs/1.0"
    def log_message(self,*args): pass
    def send_bytes(self, code, payload, ctype):
        self.send_response(code); self.send_header("Content-Type",ctype); self.send_header("Content-Length",str(len(payload)))
        self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(payload)
    def send_json(self,code,obj): self.send_bytes(code,json.dumps(obj,ensure_ascii=False).encode(), "application/json; charset=utf-8")
    def body(self):
        n=min(int(self.headers.get("Content-Length","0")),2_500_000)
        return json.loads(self.rfile.read(n) or b"{}")
    def do_GET(self):
        u=urlparse(self.path); path=unquote(u.path)
        if path=="/api/docs": return self.send_json(200,{"documents":list_documents()})
        m=re.fullmatch(r"/api/docs/([a-f0-9-]{36})",path)
        if m:
            d=load_doc(m.group(1))
            return self.send_json(200,d) if d else self.send_json(404,{"error":"Document not found"})
        m=re.fullmatch(r"/api/docs/([a-f0-9-]{36})/export\.pdf",path)
        if m:
            try:
                out=export_pdf(m.group(1)); payload=out.read_bytes()
                self.send_bytes(200,payload,"application/pdf")
                try: shutil.copy2(out,Path("/storage/emulated/0/Download")/out.name)
                except Exception: pass
            except Exception as e: self.send_json(400,{"error":str(e)})
            return
        if path=="/" or path=="/index.html": path="/index.html"
        target=(STATIC/path.lstrip("/")).resolve()
        if not str(target).startswith(str(STATIC.resolve())) or not target.is_file():
            return self.send_json(404,{"error":"Not found"})
        ctype="text/html; charset=utf-8" if target.suffix==".html" else "text/plain; charset=utf-8"
        self.send_bytes(200,target.read_bytes(),ctype)
    def do_POST(self):
        path=urlparse(self.path).path
        try: data=self.body()
        except Exception: return self.send_json(400,{"error":"Invalid JSON"})
        if path=="/api/docs":
            d=create_document(str(data.get("title","Untitled document")))
            return self.send_json(201,d)
        m=re.fullmatch(r"/api/docs/([a-f0-9-]{36})/export",path)
        if m:
            try:
                d=load_doc(m.group(1))
                if not d: return self.send_json(404,{"error":"Document not found"})
                name=str(data.get("filename") or d["title"])[:140]
                out=export_pdf(m.group(1),ROOT/"exports"/(re.sub(r'[^\w .-]','_',name)+".pdf"))
                return self.send_json(200,{"url":"/api/docs/"+m.group(1)+"/export.pdf","filename":out.name})
            except Exception as e: return self.send_json(400,{"error":str(e)})
        m=re.fullmatch(r"/api/docs/([a-f0-9-]{36})/(duplicate|rename)",path)
        if m:
            result=duplicate_document(m.group(1)) if m.group(2)=="duplicate" else rename_document(m.group(1),data.get("title","Untitled document"))
            return self.send_json(200,result) if result else self.send_json(404,{"error":"Document not found"})
        return self.send_json(404,{"error":"Not found"})
    def do_PUT(self):
        m=re.fullmatch(r"/api/docs/([a-f0-9-]{36})",urlparse(self.path).path)
        if not m: return self.send_json(404,{"error":"Not found"})
        try: data=self.body()
        except Exception: return self.send_json(400,{"error":"Invalid JSON"})
        data["id"]=m.group(1)
        try: return self.send_json(200,save_doc(data))
        except Exception as e: return self.send_json(400,{"error":str(e)})
    def do_DELETE(self):
        m=re.fullmatch(r"/api/docs/([a-f0-9-]{36})",urlparse(self.path).path)
        if not m: return self.send_json(404,{"error":"Not found"})
        return self.send_json(200,{"deleted":delete_document(m.group(1))})

if __name__=="__main__":
    print("\nKAGE DOCS Offline is ready.")
    print("Open http://127.0.0.1:8080 in your browser.")
    ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
