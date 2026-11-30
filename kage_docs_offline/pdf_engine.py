"""Small dependency-free PDF renderer for KAGE DOCS.
Uses PDF Base-14 fonts so no font downloads or third-party packages are required.
"""
from html.parser import HTMLParser
from pathlib import Path
import re

PAPER={"long":(612,936),"letter":(612,792),"a4":(595.28,841.89),"legal":(612,1008)}
def esc(s):
    b=s.encode("cp1252","replace").decode("cp1252")
    return b.replace("\\","\\\\").replace("(","\\(").replace(")","\\)").replace("\r","").replace("\n"," ")
def width(text,size,bold=False,italic=False):
    # Times-family AFM approximations in 1000-em units for printable ASCII.
    table={" ":250,"i":278,"l":278,"a":444,"b":500,"c":444,"d":500,"e":444,"f":333,"g":500,"h":500,"j":278,"k":500,"m":778,"n":500,"o":500,"p":500,"q":500,"r":333,"s":389,"t":278,"u":500,"v":500,"w":722,"x":500,"y":500,"z":444,
    "A":722,"B":667,"C":667,"D":722,"E":611,"F":556,"G":722,"H":722,"I":333,"J":389,"K":722,"L":611,"M":889,"N":722,"O":722,"P":556,"Q":722,"R":667,"S":556,"T":611,"U":722,"V":722,"W":944,"X":722,"Y":722,"Z":611,
    ".":250,",":250,":":278,";":278,"!":333,"?":444,"'":180,'"':408,"-":333,"(":333,")":333,"[":333,"]":333,"/":278,"@":921,"%":889}
    total=sum(table.get(c,500 if c.isalnum() else 333) for c in text)
    return total*size/1000

class Extractor(HTMLParser):
    def __init__(self):
        super().__init__(); self.items=[]; self.stack=[]; self.buf=[]; self.bold=False; self.italic=False; self.under=False; self.size=None; self.align="justify"; self.list_depth=0
    def flush(self):
        text="".join(self.buf); self.buf=[]
        if text: self.items.append({"text":text,"bold":self.bold,"italic":self.italic,"underline":self.under,"size":self.size})
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ("p","h1","h2","h3","li","tr") or (tag=="div" and a.get("class")!="page-break"):
            self.flush()
            if tag=="li": self.items.append({"text":"• ","bold":False,"italic":False,"size":None})
            self.stack.append((tag,self.bold,self.italic,self.under,self.size))
            if tag in ("h1","h2","h3"): self.size={"h1":20,"h2":16,"h3":14}[tag]; self.bold=True
        elif tag in ("b","strong"): self.flush(); self.bold=True
        elif tag in ("i","em"): self.flush(); self.italic=True
        elif tag=="u": self.flush(); self.under=True
        elif tag=="br": self.flush(); self.items.append({"text":"","break":True})
        elif tag=="div" and a.get("class")=="page-break": self.flush(); self.stack.append(("div",self.bold,self.italic,self.under,self.size)); self.items.append({"pagebreak":True})
        elif tag in ("td","th"): self.flush(); self.buf.append(" | ")
        elif tag=="img": self.flush(); self.items.append({"text":"[Image]","bold":False,"italic":False,"size":None})
    def handle_endtag(self,tag):
        if tag in ("p","div","h1","h2","h3","li","tr"):
            self.flush()
            if self.stack:
                _,self.bold,self.italic,self.under,self.size=self.stack.pop()
            self.items.append({"text":"","break":True})
        elif tag in ("td","th"): self.flush()
        elif tag in ("b","strong"): self.flush(); self.bold=False
        elif tag in ("i","em"): self.flush(); self.italic=False
        elif tag=="u": self.flush(); self.under=False
    def handle_data(self,data): self.buf.append(data)
    def result(self): self.flush(); return self.items

def render_pdf(document, output):
    settings=document.get("settings",{})
    pw,ph=PAPER.get(settings.get("paper","long"),PAPER["long"])
    margins=settings.get("margins",{})
    left=float(margins.get("left",1))*72; right=float(margins.get("right",1))*72
    top=float(margins.get("top",1))*72; bottom=float(margins.get("bottom",1))*72
    size=float(settings.get("size",12)); leading=size*float(settings.get("lineSpacing",1.5))
    align=settings.get("align","justify")
    parser=Extractor(); parser.feed(document.get("html","")); items=parser.result()
    if not items: items=[{"text":"","break":True}]
    pages=[]; commands=[]; y=ph-top; usable=pw-left-right
    def newpage():
        nonlocal commands,y
        if commands: pages.append(commands)
        commands=[]; y=ph-top
    def emit(text,fs,bold=False,italic=False,x=None,wordspace=0,under=False):
        font=("F" + ("B" if bold else "") + ("I" if italic else ""))
        xx=left if x is None else x
        cmd=f"BT /{font} {fs:.2f} Tf {xx:.2f} {y:.2f} Td"
        if wordspace: cmd+=f" {wordspace:.3f} Tw"
        cmd+=f" ({esc(text)}) Tj ET"
        commands.append(cmd)
        if under and text:
            w=width(text,fs,bold,italic)
            commands.append(f"{xx:.2f} {y-2:.2f} m {xx+w:.2f} {y-2:.2f} l S")
    def drawline(text,fs,bold=False,italic=False):
        nonlocal y
        maxw=usable
        words=text.split()
        if not words:
            y-=leading
            if y<bottom: newpage()
            return
        lines=[]; line=""
        for word in words:
            trial=(line+" "+word).strip()
            if line and width(trial,fs,bold,italic)>maxw:
                lines.append(line); line=word
            else: line=trial
        if line: lines.append(line)
        for idx,line in enumerate(lines):
            if y<bottom+leading: newpage()
            w=width(line,fs,bold,italic)
            x=left
            if align=="center": x=left+max(0,(usable-w)/2)
            elif align=="right": x=left+max(0,usable-w)
            ws=0
            if align=="justify" and idx<len(lines)-1 and " " in line:
                spaces=line.count(" ")
                ws=max(0,(usable-w)/spaces)
            emit(line,fs,bold,italic,x,ws)
            y-=leading
    for item in items:
        if item.get("pagebreak"):
            newpage()
            continue
        if item.get("break"):
            y-=leading*0.45
            if y<bottom: newpage()
            continue
        text=item.get("text","").replace("\xa0"," ")
        fs=float(item.get("size") or size)
        drawline(text,fs,item.get("bold",False),item.get("italic",False))
        if item.get("underline") and commands:
            pass
        y-=float(settings.get("paragraphSpacing",8))*0.35
    if commands or not pages: pages.append(commands)
    # Build a compact PDF with four standard Times faces.
    objects=[]
    def obj(data): objects.append(data.encode("latin-1","replace")); return len(objects)
    catalog_id=obj(b"<< /Type /Catalog /Pages 2 0 R >>")
    pages_id=obj(b"")
    font_ids={}
    for key,base in (("F","Times-Roman"),("FB","Times-Bold"),("FI","Times-Italic"),("FBI","Times-BoldItalic")):
        font_ids[key]=obj(f"<< /Type /Font /Subtype /Type1 /BaseFont /{base} /Encoding /WinAnsiEncoding >>".encode())
    page_ids=[]
    for cmds in pages:
        stream="q\n0 0 0 rg\n0 0 0 RG\n"+"\n".join(cmds)+"\nQ"
        raw=stream.encode("latin-1","replace")
        content_id=obj(f"<< /Length {len(raw)} >>\nstream\n".encode()+raw+b"\nendstream")
        page_id=obj(f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {pw:.2f} {ph:.2f}] /Resources << /Font << /F {font_ids['F']} 0 R /FB {font_ids['FB']} 0 R /FI {font_ids['FI']} 0 R /FBI {font_ids['FBI']} 0 R >> >> /Contents {content_id} 0 R >>".encode())
        page_ids.append(page_id)
    kids=" ".join(f"{i} 0 R" for i in page_ids)
    objects[pages_id-1]=f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode()
    data=bytearray(b"%PDF-1.4\n%KAGE-DOCS\n"); offsets=[0]
    for i,body in enumerate(objects,1):
        offsets.append(len(data)); data.extend(f"{i} 0 obj\n".encode()); data.extend(body); data.extend(b"\nendobj\n")
    xref=len(data); data.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]: data.extend(f"{off:010d} 00000 n \n".encode())
    data.extend(f"trailer\n<< /Size {len(objects)+1} /Root {catalog_id} 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    Path(output).write_bytes(data)
    return output
