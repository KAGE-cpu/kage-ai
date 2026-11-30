#!/usr/bin/env python3
"""KAGE DOCS Offline. Standard-library HTTP server, JSON storage and reusable tools."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, unquote
import base64, json, re, shutil, time, uuid, os, traceback

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
STATIC = ROOT / "static"
EXPORTS = ROOT / "exports"
for folder in (DOCS, STATIC, EXPORTS):
    folder.mkdir(parents=True, exist_ok=True)
HOST, PORT = "127.0.0.1", 8080
PAPER_SIZES = {"long": (612, 936), "letter": (612, 792), "a4": (595.28, 841.89), "legal": (612, 1008)}
DEFAULT_SETTINGS = {"paper":"long","margins":{"top":1,"right":1,"bottom":1,"left":1},
 "font":"Times New Roman","size":12,"lineSpacing":1.5,"align":"justify","paragraphSpacing":8,"pageNumbers":False}

def _uuid(value):
    try: return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError): return None

def _safe_title(value):
    raw = str(value or "Untitled document")
    cleaned = "".join(ch if ord(ch) >= 32 and ch not in "/\\\\:" else " " for ch in raw)
    return cleaned.strip()[:120] or "Untitled document"

def normalize_settings(value):
    value = value if isinstance(value, dict) else {}
    out = dict(DEFAULT_SETTINGS)
    for key in ("paper","font","size","lineSpacing","align","paragraphSpacing","pageNumbers"):
        if key in value: out[key] = value[key]
    out["paper"] = out["paper"] if out["paper"] in PAPER_SIZES else "long"
    out["font"] = str(out["font"]) if str(out["font"]) in ("Times New Roman","Arial","Courier New","Georgia") else "Times New Roman"
    out["size"] = max(6, min(72, float(out["size"])))
    out["lineSpacing"] = max(1, min(2, float(out["lineSpacing"])))
    out["paragraphSpacing"] = max(0, min(72, float(out["paragraphSpacing"])))
    out["align"] = out["align"] if out["align"] in ("left","center","right","justify") else "justify"
    margins = value.get("margins", {})
    out["margins"] = {k:max(.25,min(2.0,float(margins.get(k,1)))) for k in ("top","right","bottom","left")} if isinstance(margins,dict) else dict(DEFAULT_SETTINGS["margins"])
    out["pageNumbers"] = bool(out["pageNumbers"])
    return out

def normalize_run(run):
    if not isinstance(run, dict): run = {"text":str(run)}
    text = str(run.get("text",""))[:100000]
    out = {"text":text}
    for key in ("bold","italic","underline","strike","sup","sub"):
        out[key] = bool(run.get(key,False))
    for key in ("color","highlight","font"):
        if run.get(key) is not None:
            val = str(run[key])[:80]
            if key=="font" and val not in ("Times New Roman","Arial","Courier New","Georgia"): continue
            if key in ("color","highlight") and not re.fullmatch(r"#[0-9a-fA-F]{6}",val): continue
            out[key] = val
    if run.get("size") is not None:
        try: out["size"] = max(6,min(72,float(run["size"])))
        except (TypeError,ValueError): pass
    return out

def normalize_block(block):
    if not isinstance(block,dict): raise ValueError("Each block must be an object")
    kind = block.get("type","paragraph")
    if kind not in ("paragraph","heading","list","table","image","pagebreak","hr"): raise ValueError("Unsupported block type")
    out = {"type":kind,"align":block.get("align","inherit")}
    if out["align"] not in ("inherit","left","center","right","justify"): out["align"]="inherit"
    if kind in ("paragraph","heading","list"):
        out["runs"]=[normalize_run(x) for x in block.get("runs",[])[:1000]]
        if kind=="heading": out["level"]=max(1,min(3,int(block.get("level",1))))
        if kind=="list":
            out["ordered"]=bool(block.get("ordered",False))
            out["items"]=[ [normalize_run(r) for r in item[:1000]] for item in block.get("items",[])[:500] if isinstance(item,list)]
        out["spacing"]=max(0,min(72,float(block.get("spacing",0))))
    elif kind=="table":
        rows=block.get("rows",[])
        out["rows"]=[[ [normalize_run(r) for r in cell[:200]] if isinstance(cell,list) else [normalize_run({"text":cell})] for cell in row[:20]] for row in rows[:100] if isinstance(row,list)]
    elif kind=="image":
        src=str(block.get("src",""))
        if not src.startswith("data:image/jpeg;base64,") or len(src)>5_000_000: src=""
        out.update({"src":src,"width":max(20,min(1200,int(block.get("width",480)))),"alt":str(block.get("alt","Image"))[:200]})
    return out

def normalize_doc(data):
    if not isinstance(data,dict): raise ValueError("Document must be an object")
    blocks=data.get("blocks",[])
    if not isinstance(blocks,list) or len(blocks)>5000: raise ValueError("Invalid document blocks")
    # One-time compatibility migration for documents from the earlier HTML prototype.
    if not blocks and data.get("html"):
        from html.parser import HTMLParser
        class P(HTMLParser):
            def __init__(self): super().__init__(); self.blocks=[]; self.buf=[]; self.bold=False; self.italic=False; self.under=False; self.tag="paragraph"
            def flush(self):
                if self.buf:
                    self.blocks.append({"type":self.tag,"runs":[{"text":"".join(self.buf),"bold":self.bold,"italic":self.italic,"underline":self.under}]}); self.buf=[]
            def handle_starttag(self,t,a):
                if t in ("p","div","h1","h2","h3","li"):
                    self.flush(); self.tag="heading" if t.startswith("h") else ("list" if t=="li" else "paragraph")
                elif t in ("b","strong"): self.bold=True
                elif t in ("i","em"): self.italic=True
                elif t=="u": self.under=True
                elif t=="br": self.flush()
            def handle_endtag(self,t):
                if t in ("p","div","h1","h2","h3","li"): self.flush(); self.tag="paragraph"
                elif t in ("b","strong"): self.bold=False
                elif t in ("i","em"): self.italic=False
                elif t=="u": self.under=False
            def handle_data(self,d): self.buf.append(d)
        p=P(); p.feed(str(data.get("html",""))[:2_000_000]); p.flush(); blocks=p.blocks
    return {"id":_uuid(data.get("id")) or str(uuid.uuid4()),"title":_safe_title(data.get("title")),
      "settings":normalize_settings(data.get("settings")),"blocks":[normalize_block(b) for b in blocks],
      "created":int(data.get("created") or time.time()),"updated":int(data.get("updated") or time.time())}

def _path(doc_id):
    ident=_uuid(doc_id)
    if not ident: raise ValueError("Invalid document ID")
    return DOCS/(ident+".json")

def get_document(doc_id):
    """Return a stored canonical JSON document, or None when it does not exist."""
    try: p=_path(doc_id)
    except ValueError: return None
    if not p.exists(): return None
    try: return normalize_doc(json.loads(p.read_text(encoding="utf-8")))
    except (OSError,ValueError,TypeError,json.JSONDecodeError): return None

def _save(data):
    doc=normalize_doc(data); doc["updated"]=int(time.time())
    path=_path(doc["id"]); temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8"); temp.replace(path)
    return doc

def list_documents():
    """List recent documents, newest first."""
    result=[]
    for p in DOCS.glob("*.json"):
        d=get_document(p.stem)
        if d: result.append({k:d[k] for k in ("id","title","created","updated")})
    return sorted(result,key=lambda x:x["updated"],reverse=True)

def create_document(title="Untitled document"):
    """Create a blank homework-formatted document."""
    return _save({"id":str(uuid.uuid4()),"title":title,"settings":DEFAULT_SETTINGS,"blocks":[{"type":"paragraph","runs":[]}]})

def delete_document(doc_id):
    """Delete one document from local storage."""
    try: p=_path(doc_id)
    except ValueError: return False
    if p.exists(): p.unlink(); return True
    return False

def rename_document(doc_id,title):
    """Rename a document without changing its contents."""
    d=get_document(doc_id)
    if not d: return None
    d["title"]=_safe_title(title); return _save(d)

def duplicate_document(doc_id):
    """Create an independent copy of a document."""
    d=get_document(doc_id)
    if not d: return None
    d["id"]=str(uuid.uuid4()); d["title"]=_safe_title(d["title"]+" copy"); d["created"]=int(time.time())
    return _save(d)

def set_settings(doc_id,settings):
    """Update validated page and default text settings."""
    d=get_document(doc_id)
    if not d: return None
    d["settings"]=normalize_settings(settings); return _save(d)

def append_block(doc_id,block):
    """Append one typed block to the canonical document."""
    d=get_document(doc_id)
    if not d: return None
    d["blocks"].append(normalize_block(block)); return _save(d)

def insert_block(doc_id,index,block):
    """Insert a typed block at a zero-based position."""
    d=get_document(doc_id)
    if not d: return None
    d["blocks"].insert(max(0,min(len(d["blocks"]),int(index))),normalize_block(block)); return _save(d)

def replace_text(doc_id,old,new):
    """Replace literal text across text runs while retaining run formatting."""
    d=get_document(doc_id)
    if not d: return None
    if not str(old): return _save(d)
    for block in d["blocks"]:
        groups=[]
        if "runs" in block: groups.append(block["runs"])
        groups.extend(block.get("items",[]))
        for row in block.get("rows",[]):
            groups.extend(row)
        for group in groups:
            for run in group: run["text"]=run["text"].replace(str(old),str(new))
    return _save(d)

def apply_style_to_range(doc_id,start,end,style):
    """Apply a style to a linear text range in document run order."""
    d=get_document(doc_id)
    if not d: return None
    keys=("bold","italic","underline","strike","color","highlight","font","size","sup","sub")
    offset=0
    for block in d["blocks"]:
        groups=[]
        if "runs" in block: groups.append(block["runs"])
        groups.extend(block.get("items",[]))
        for row in block.get("rows",[]): groups.extend(row)
        for group in groups:
            for run in group:
                a,b=offset,offset+len(run["text"]); offset=b
                if b>start and a<end:
                    for k in keys:
                        if k in style: run[k]=style[k]
    return _save(d)

def _validate_pdf_file(path):
    """Reject truncated or structurally broken output before offering it to the user."""
    raw=Path(path).read_bytes()
    if len(raw)<100 or not raw.startswith(b"%PDF-1.4") or b"%%EOF" not in raw:
        raise ValueError("PDF engine produced an incomplete file")
    marker=raw.rfind(b"startxref")
    if marker<0: raise ValueError("PDF is missing its cross-reference table")
    try: offset=int(raw[marker+9:].strip().splitlines()[0])
    except (ValueError,IndexError): raise ValueError("PDF cross-reference pointer is invalid")
    if offset<0 or raw[offset:offset+4]!=b"xref":
        raise ValueError("PDF cross-reference table is invalid")
    return raw

def save_pdf_to_device(source, directories=None):
    """Save and verify a PDF in shared phone storage, with a project-folder fallback."""
    source=Path(source)
    candidates=directories or [
        Path("/storage/emulated/0/Download/KAGE DOCS"),
        Path("/storage/emulated/0/Documents/Pydroid3/KAGE DOCS/Exports"),
        EXPORTS
    ]
    failures=[]
    for folder in candidates:
        try:
            folder=Path(folder)
            folder.mkdir(parents=True,exist_ok=True)
            destination=folder/source.name
            if destination.resolve()!=source.resolve():
                shutil.copy2(source,destination)
            saved=destination.read_bytes()
            if len(saved)!=source.stat().st_size or not saved.startswith(b"%PDF-1.4") or b"%%EOF" not in saved:
                raise OSError("Saved PDF verification failed")
            return destination
        except Exception as exc:
            failures.append(f"{folder}: {exc}")
    raise OSError("Could not save PDF to device storage. " + " | ".join(failures))

def export_pdf(doc_id,output_path=None):
    """Render, validate and persist a canonical JSON document as a PDF."""
    d=get_document(doc_id)
    if not d: raise FileNotFoundError("Document not found")
    from pdf_engine import render_pdf
    name="".join(ch if ch.isalnum() or ch in " .-_" else "_" for ch in d["title"])[:100].strip(" .") or "document"
    out=Path(output_path) if output_path else EXPORTS/(name+".pdf")
    out.parent.mkdir(parents=True,exist_ok=True)
    render_pdf(d,out)
    _validate_pdf_file(out)
    return out

class Handler(BaseHTTPRequestHandler):
    server_version="KAGEDocs/2.0"
    def log_message(self,*args): pass
    def send_data(self,status,data,ctype,extra_headers=None):
        self.send_response(status); self.send_header("Content-Type",ctype); self.send_header("Content-Length",str(len(data))); self.send_header("Cache-Control","no-store")
        for key,value in (extra_headers or {}).items(): self.send_header(key,str(value))
        self.end_headers(); self.wfile.write(data)
    def send_json(self,status,obj): self.send_data(status,json.dumps(obj,ensure_ascii=False).encode("utf-8"),"application/json; charset=utf-8")
    def body(self):
        n=int(self.headers.get("Content-Length","0"))
        if n<0 or n>6_000_000: raise ValueError("Request too large")
        value=json.loads(self.rfile.read(n) or b"{}")
        if not isinstance(value,dict): raise ValueError("JSON body must be an object")
        return value
    def do_GET(self):
        path=unquote(urlparse(self.path).path)
        if path.startswith("/exports/"):
            name=Path(path).name
            target=(EXPORTS/name).resolve()
            if target.parent!=EXPORTS.resolve() or not target.is_file(): return self.send_json(404,{"error":"PDF not found"})
            return self.send_data(200,target.read_bytes(),"application/pdf")
        if path=="/api/docs": return self.send_json(200,{"documents":list_documents()})
        m=re.fullmatch(r"/api/docs/([a-f0-9-]{36})(/export(?:\\.pdf)?)?",path)
        if m:
            d=get_document(m.group(1))
            if not d: return self.send_json(404,{"error":"Document not found"})
            if m.group(2):
                try:
                    out=export_pdf(m.group(1)); saved=save_pdf_to_device(out); payload=_validate_pdf_file(saved)
                    self.send_data(200,payload,"application/pdf",{"Content-Disposition":f'attachment; filename="{saved.name}"',"X-KAGE-Saved-To":str(saved)})
                except Exception as e:
                    traceback.print_exc()
                    self.send_json(500,{"error":str(e),"type":type(e).__name__})
                return
            return self.send_json(200,d)
        target=(STATIC/("index.html" if path in ("/","/index.html") else path.lstrip("/"))).resolve()
        if not str(target).startswith(str(STATIC.resolve())+os.sep) or not target.is_file(): return self.send_json(404,{"error":"Not found"})
        ctype="text/html; charset=utf-8" if target.suffix==".html" else "text/plain; charset=utf-8"
        self.send_data(200,target.read_bytes(),ctype)
    def do_POST(self):
        path=urlparse(self.path).path
        try: data=self.body()
        except Exception as e: return self.send_json(400,{"error":str(e)})
        try:
            if path=="/api/docs": return self.send_json(201,create_document(data.get("title","Untitled document")))
            m=re.fullmatch(r"/api/docs/([a-f0-9-]{36})/(duplicate|rename|export)",path)
            if not m: return self.send_json(404,{"error":"Not found"})
            ident,action=m.groups()
            if action=="duplicate":
                d=duplicate_document(ident); return self.send_json(200,d) if d else self.send_json(404,{"error":"Document not found"})
            if action=="rename":
                d=rename_document(ident,data.get("title")); return self.send_json(200,d) if d else self.send_json(404,{"error":"Document not found"})
            d=get_document(ident)
            if not d: return self.send_json(404,{"error":"Document not found"})
            raw_name=str(data.get("filename") or d["title"])
            filename="".join(ch if ch.isalnum() or ch in " .-_" else "_" for ch in raw_name)[:120].strip(" .") or "homework"
            out=export_pdf(ident,EXPORTS/(filename+".pdf"))
            saved=save_pdf_to_device(out)
            payload=_validate_pdf_file(saved)
            return self.send_data(200,payload,"application/pdf",{
                "Content-Disposition":f'attachment; filename="{saved.name}"',
                "X-KAGE-Saved-To":str(saved)
            })
        except Exception as e:
            traceback.print_exc()
            return self.send_json(500,{"error":str(e),"type":type(e).__name__})
    def do_PUT(self):
        m=re.fullmatch(r"/api/docs/([a-f0-9-]{36})",urlparse(self.path).path)
        if not m: return self.send_json(404,{"error":"Not found"})
        try:
            data=self.body(); data["id"]=m.group(1)
            if not get_document(m.group(1)): return self.send_json(404,{"error":"Document not found"})
            return self.send_json(200,_save(data))
        except Exception as e: return self.send_json(400,{"error":str(e)})
    def do_DELETE(self):
        m=re.fullmatch(r"/api/docs/([a-f0-9-]{36})",urlparse(self.path).path)
        if not m: return self.send_json(404,{"error":"Not found"})
        try: return self.send_json(200,{"deleted":delete_document(m.group(1))})
        except Exception as e: return self.send_json(400,{"error":str(e)})

if __name__=="__main__":
    print("\\nKAGE DOCS Offline — local server ready.")
    print("Open http://127.0.0.1:8080 in your browser.")
    ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
