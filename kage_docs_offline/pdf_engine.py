"""Pure-Python PDF 1.4 writer for KAGE DOCS canonical JSON documents.
Uses the PDF Base-14 Times faces and WinAnsi encoding; no third-party modules.
"""
from pathlib import Path
import base64, re

PAPER={"long":(612,936),"letter":(612,792),"a4":(595.28,841.89),"legal":(612,1008)}
# Standard Times-Roman AFM widths for ASCII 32..126 (1000 em units).
_ASCII=[250,333,408,500,500,833,778,180,333,333,500,564,250,333,250,278,
        500,500,500,500,500,500,500,500,500,500,278,278,564,564,564,444,
        921,722,667,667,722,611,556,722,722,333,389,722,611,889,722,722,
        556,722,667,556,611,722,722,944,722,722,611,333,278,333,469,500,
        333,444,500,444,500,444,333,500,500,278,278,500,278,778,500,500,
        500,500,333,389,278,500,500,722,500,500,444,480,200,480,541]
# Exact Times-Bold AFM advances for ASCII 32..126 (1000 em units).
_TIMES_BOLD_ASCII=[250,333,555,500,500,1000,833,333,333,333,500,570,250,333,250,278,
 500,500,500,500,500,500,500,500,500,500,333,333,570,570,570,500,
 930,722,667,722,722,667,611,778,778,389,500,778,667,944,722,778,
 611,778,722,556,667,722,722,1000,722,722,667,333,278,333,581,500,
 333,500,556,444,556,444,333,500,556,278,333,556,278,833,556,500,
 556,556,444,389,333,556,500,722,500,500,444,394,220,394,520]
# Helvetica AFM ASCII advances for regular/bold; oblique faces share advances.
_HELVETICA_ASCII=[278,278,355,556,556,889,667,222,333,333,389,584,278,333,278,278,
 556,556,556,556,556,556,556,556,556,556,278,278,584,584,584,556,
 1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,
 667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,
 222,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,
 556,556,333,500,278,556,500,722,500,500,500,334,260,334,584]
_HELVETICA_BOLD_ASCII=[278,333,474,556,556,889,722,278,333,333,389,584,278,333,278,278,
 556,556,556,556,556,556,556,556,556,556,333,333,584,584,584,611,
 975,722,722,722,722,667,611,778,722,278,556,722,611,833,722,778,
 667,778,722,667,611,722,667,944,667,667,611,333,278,333,584,556,
 278,556,611,556,611,556,333,611,611,278,278,556,278,889,611,611,
 611,611,389,556,333,611,556,778,556,556,500,389,280,389,584]
# Standard Times AFM ASCII advances for all four faces (32..126).
_TIMES_ITALIC_ASCII=[250,333,420,500,500,833,778,333,333,333,500,675,250,333,250,278,
 500,500,500,500,500,500,500,500,500,500,333,333,675,675,675,500,
 920,611,611,667,722,611,611,722,722,333,444,667,556,833,667,722,
 611,722,611,500,556,722,611,833,611,556,556,389,278,389,422,500,
 333,500,500,444,500,444,278,500,500,278,278,444,278,722,500,500,
 500,500,389,389,278,500,444,667,444,444,389,400,275,400,541]
_TIMES_BOLDITALIC_ASCII=[250,389,555,500,500,833,778,333,333,333,500,570,250,333,250,278,
 500,500,500,500,500,500,500,500,500,500,333,333,570,570,570,500,
 832,667,667,667,722,667,667,722,778,389,500,667,611,889,722,722,
 611,722,667,556,611,722,667,889,667,611,611,333,278,333,570,500,
 333,500,500,444,500,444,333,500,556,278,278,500,278,778,556,500,
 500,500,389,389,278,556,444,667,500,444,389,348,220,348,570]
def _glyph(c,bold=False,italic=False):
    cp=ord(c)
    if cp==32: return 250
    if 33<=cp<=126:
        if bold and italic:return _TIMES_BOLDITALIC_ASCII[cp-32]
        if bold:return _TIMES_BOLD_ASCII[cp-32]
        if italic:return _TIMES_ITALIC_ASCII[cp-32]
        return _ASCII[cp-32]
    # WinAnsi punctuation/Latin-1 fallback metrics. Unsupported Unicode is mapped to '?'.
    ext={160:250,161:333,162:500,163:500,164:500,165:500,166:200,167:500,168:333,169:760,
         170:276,171:500,172:564,173:333,174:760,175:333,176:400,177:564,178:300,179:300,
         180:333,181:576,182:453,183:250,184:333,185:300,186:276,187:500,188:750,189:750,190:750,
         191:444,192:722,193:722,194:722,195:722,196:722,197:722,198:889,199:667,200:611,201:611,
         202:611,203:611,204:333,205:333,206:333,207:333,208:722,209:722,210:722,211:722,212:722,
         213:722,214:722,215:564,216:722,217:722,218:722,219:722,220:722,221:722,222:556,223:500,
         224:444,225:444,226:444,227:444,228:444,229:444,230:667,231:444,232:444,233:444,234:444,
         235:444,236:278,237:278,238:278,239:278,240:500,241:500,242:500,243:500,244:500,245:500,
         246:500,247:564,248:500,249:500,250:500,251:500,252:500,253:500,254:500,255:500}
    return ext.get(cp,500)
def _winansi(text):
    out=[]
    for c in text:
        try: c.encode("cp1252"); out.append(c)
        except UnicodeEncodeError:
            # Closest common WinAnsi punctuation; otherwise a safe question mark.
            out.append({"\u2018":"'","\u2019":"'","\u201c":'"',"\u201d":'"',"\u2013":"-","\u2014":"-","\u2026":"..."}.get(c,"?"))
    return "".join(out)
def _esc(text):
    # Encode PDF literal strings as WinAnsi bytes. Octal escapes keep the
    # content stream ASCII while preserving the correct WinAnsi byte values.
    raw=_winansi(str(text)).replace("\r","").replace("\n"," ").encode("cp1252","replace")
    out=[]
    for byte in raw:
        if byte in (40,41,92): out.append("\\"+chr(byte))
        elif byte<32 or byte>=127: out.append("\\%03o" % byte)
        else: out.append(chr(byte))
    return "".join(out)
def _color(value,default=(0,0,0)):
    if not isinstance(value,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",value): return default
    return tuple(int(value[i:i+2],16)/255 for i in (1,3,5))
def _font(run,default_font="Times New Roman"):
    family=str(run.get("font",default_font)).lower()
    prefix="H" if family=="arial" else ("C" if family=="courier new" else "T")
    return prefix+("B" if run.get("bold") else "")+("I" if run.get("italic") else "") if (run.get("bold") or run.get("italic")) else prefix+"R"
def _run_width(text,run,size,default_font="Times New Roman"):
    family=str(run.get("font",default_font)).lower()
    if family=="courier new": return len(_winansi(text))*600*size/1000
    bold=bool(run.get("bold")); italic=bool(run.get("italic"))
    if family=="arial":
        metrics=_HELVETICA_BOLD_ASCII if bold else _HELVETICA_ASCII
        return sum((metrics[ord(ch)-32] if 32<=ord(ch)<=126 else 556 if ch=="€" else 500) for ch in _winansi(text))*size/1000
    return sum(_glyph(c,bold,italic) for c in _winansi(text))*size/1000

class PDFWriter:
    def __init__(self): self.objects=[]; self.images={}
    def add(self,data): self.objects.append(data if isinstance(data,bytes) else data.encode("latin-1","replace")); return len(self.objects)
    def build(self,pages,fonts,pw,ph):
        pages_id=self.add(b""); catalog=self.add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>")
        kids=[]
        for commands in pages:
            stream=("q\n"+"\n".join(commands)+"\nQ").encode("latin-1","replace")
            content=self.add(f"<< /Length {len(stream)} >>\nstream\n".encode()+stream+b"\nendstream")
            xobjs=" ".join(f"/Im{k} {v} 0 R" for k,v in self.images.items())
            page=self.add(f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {pw:.2f} {ph:.2f}] /Resources << /Font << "+" ".join(f"/{k} {v} 0 R" for k,v in fonts.items())+f" >> /XObject << {xobjs} >> >> /Contents {content} 0 R >>")
            kids.append(page)
        # Build the complete page-tree object as text, then encode once.
        # Never mix str and bytes in the concatenation (Android Python raises TypeError).
        pages_tree = (
            f"<< /Type /Pages /Kids [{' '.join(str(x) + ' 0 R' for x in kids)}] "
            f"/Count {len(kids)} >>"
        )
        self.objects[pages_id-1] = pages_tree.encode("latin-1")
        out=bytearray(b"%PDF-1.4\n%KAGE-DOCS\n"); offsets=[0]
        for i,obj in enumerate(self.objects,1):
            offsets.append(len(out)); out.extend(f"{i} 0 obj\n".encode()); out.extend(obj); out.extend(b"\nendobj\n")
        xref=len(out); out.extend(f"xref\n0 {len(self.objects)+1}\n0000000000 65535 f \n".encode())
        for off in offsets[1:]: out.extend(f"{off:010d} 00000 n \n".encode())
        out.extend(f"trailer\n<< /Size {len(self.objects)+1} /Root {catalog} 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
        return bytes(out)

def render_pdf(document,output):
    settings=document.get("settings",{}); pw,ph=PAPER.get(settings.get("paper","long"),PAPER["long"])
    m=settings.get("margins",{}); left=float(m.get("left",1))*72; right=float(m.get("right",1))*72
    top=float(m.get("top",1))*72; bottom=float(m.get("bottom",1))*72
    usable=max(50,pw-left-right); base=float(settings.get("size",12)); leading=base*float(settings.get("lineSpacing",1.5))
    default_align=settings.get("align","justify"); y=ph-top; pages=[]; commands=[]; images={}
    def page(force=False):
        nonlocal y,commands
        if commands or force: pages.append(commands)
        commands=[]; y=ph-top
    def ensure(height):
        nonlocal y
        if y-height<bottom: page()
    def text_cmd(text,x,baseline,run,fs,wordspace=0):
        font=_font(run,settings.get("font","Times New Roman")); color=_color(run.get("color"))
        w=_run_width(text,run,fs,settings.get("font","Times New Roman"))
        if run.get("highlight"):
            hc=_color(run.get("highlight"),(1,1,0))
            commands.append(f"{hc[0]:.3f} {hc[1]:.3f} {hc[2]:.3f} rg {x:.2f} {baseline-3:.2f} {w:.2f} {fs+4:.2f} re f")
        actual_fs=fs*.7 if run.get("sup") or run.get("sub") else fs
        actual_y=baseline+(fs*.3 if run.get("sup") else (-fs*.2 if run.get("sub") else 0))
        cmd=f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg BT /{font} {actual_fs:.2f} Tf {x:.2f} {actual_y:.2f} Td"
        if wordspace: cmd+=f" {wordspace:.3f} Tw"
        cmd+=f" ({_esc(text)}) Tj ET"; commands.append(cmd)
        if run.get("underline") or run.get("strike"):
            yy=baseline-(2 if run.get("underline") else fs*.3)
            commands.append(f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} RG 0.6 w {x:.2f} {yy:.2f} m {x+w:.2f} {yy:.2f} l S")
    def wrap_runs(runs,maxw):
        # Keep explicit editor line breaks as hard line breaks in the PDF.
        # Previously whitespace-only tokens (including newlines) were discarded.
        lines=[]; line=[]; width=0
        for run in runs:
            raw=str(run.get("text","")).replace("\r","")
            chunks=raw.split("\n")
            for chunk_index,chunk in enumerate(chunks):
                for part in re.findall(r"\S+\s*|\s+",chunk):
                    if not part.strip(): continue
                    word=part.strip()
                    fs=float(run.get("size",base))
                    ww=_run_width(word,run,fs,settings.get("font","Times New Roman"))
                    sw=_run_width(" ",line[-1][1],float(line[-1][1].get("size",base)),settings.get("font","Times New Roman")) if line else 0
                    if line and width+sw+ww>maxw:
                        lines.append(line); line=[]; width=0; sw=0
                    line.append((word,run)); width+=sw+ww
                if chunk_index < len(chunks)-1:
                    # An empty line is meaningful: it preserves consecutive newlines.
                    lines.append(line); line=[]; width=0
        if line or not lines: lines.append(line)
        return lines

    def draw_runs(runs,align=None,indent=0,bullet=None,width_override=None,x_override=None):
        nonlocal y
        align=align if align in ("left","right","center","justify") else default_align
        maxw=max(20,(width_override if width_override is not None else usable)-indent)
        lines=wrap_runs(runs,maxw)
        if not lines:
            ensure(leading); y-=leading; return 1
        for li,line in enumerate(lines):
            line_leading=max(leading,max((float(run.get("size",base))*float(settings.get("lineSpacing",1.5)) for word,run in line),default=leading))
            ensure(line_leading)
            widths=[_run_width(word,run,float(run.get("size",base)),settings.get("font","Times New Roman")) for word,run in line]
            natural=[_run_width(" ",line[i][1],float(line[i][1].get("size",base)),settings.get("font","Times New Roman")) for i in range(max(0,len(line)-1))]
            natural_total=sum(natural); spaces=len(natural); total=sum(widths)
            extra=max(0,maxw-total-natural_total) if align=="justify" and li<len(lines)-1 and spaces else 0
            gap=extra/spaces if spaces else 0
            linew=total+natural_total+extra
            x=(x_override if x_override is not None else left)+indent
            if x_override is None:
                if align=="center": x+=max(0,(maxw-linew)/2)
                elif align=="right": x+=max(0,maxw-linew)
            if bullet and li==0:
                commands.append(f"BT /TR {base:.2f} Tf {left+indent-12:.2f} {y:.2f} Td ({_esc(bullet)}) Tj ET")
            for idx,(word,run) in enumerate(line):
                text_cmd(word,x,y,run,float(run.get("size",base)))
                x+=widths[idx]+(natural[idx]+gap if idx<spaces else 0)
            y-=line_leading
        return len(lines)

    def draw_table(block):
        nonlocal y
        rows=block.get("rows",[])
        if not rows:return
        cols=max(1,max((len(r) for r in rows),default=1))
        cw=usable/cols
        pad=5
        for row in rows:
            cell_runs=[cell if isinstance(cell,list) else [{"text":str(cell)}] for cell in row]
            wrapped=[wrap_runs(cell,max(20,cw-pad*2)) for cell in cell_runs]
            line_count=max(1,max((len(v) for v in wrapped),default=1))
            cell_leading=max(leading,max((float(run.get("size",base))*float(settings.get("lineSpacing",1.5)) for cell in cell_runs for run in cell),default=leading))
            row_h=max(24,line_count*cell_leading+pad*2)
            ensure(row_h)
            top_y=y
            for ci in range(cols):
                x=left+ci*cw
                commands.append(f"0 0 0 RG 0.6 w {x:.2f} {top_y-row_h:.2f} {cw:.2f} {row_h:.2f} re S")
                cell_lines=wrapped[ci] if ci<len(wrapped) else []
                for li,line in enumerate(cell_lines):
                    baseline=top_y-pad-10-li*cell_leading
                    xx=x+pad
                    for wi,(word,run) in enumerate(line):
                        fs=float(run.get("size",base))
                        text_cmd(word,xx,baseline,run,fs)
                        xx+=_run_width(word,run,fs,settings.get("font","Times New Roman"))
                        if wi<len(line)-1: xx+=_run_width(" ",run,fs,settings.get("font","Times New Roman"))
            y-=row_h
    def block_text(block):
        return block.get("runs",[])
    for block in document.get("blocks",[]):
        kind=block.get("type","paragraph")
        if kind=="pagebreak": page(force=bool(commands)); continue
        if kind=="hr":
            ensure(12); commands.append(f"0 0 0 RG 0.6 w {left:.2f} {y-5:.2f} m {pw-right:.2f} {y-5:.2f} l S"); y-=14; continue
        if kind=="image":
            src=block.get("src","")
            try:
                raw=base64.b64decode(src.split(",",1)[1],validate=True)
                # JPEG dimensions from SOF marker; only baseline/progressive DCT JPEG data is embedded.
                pos=2; iw=ih=0
                while pos<len(raw)-9:
                    if raw[pos]!=255: pos+=1; continue
                    marker=raw[pos+1]; length=int.from_bytes(raw[pos+2:pos+4],"big")
                    if marker in (192,193,194,195): ih=int.from_bytes(raw[pos+5:pos+7],"big"); iw=int.from_bytes(raw[pos+7:pos+9],"big"); break
                    pos+=2+length
                if iw and ih:
                    key=len(images)+1; imgobj=PDFWriter().add(b"") # replaced below
                    # Store image streams after the page/font objects are allocated.
                    images[key]=(iw,ih,raw)
                    width=min(usable,float(block.get("width",usable))); height=width*ih/iw; ensure(height)
                    commands.append(f"q {width:.2f} 0 0 {height:.2f} {left:.2f} {y-height:.2f} cm /Im{key} Do Q"); y-=height+8
                else: draw_runs([{"text":"[Image could not be decoded]"}],"left")
            except Exception: draw_runs([{"text":"[Image unavailable]"}],"left")
            continue
        if kind=="table": draw_table(block); continue
        if kind=="list":
            for list_index,item in enumerate(block.get("items",[]),1):
                bullet=(str(list_index)+".") if block.get("ordered") else "•"
                draw_runs(item,block.get("align"),18,bullet)
            continue
        runs=block_text(block)
        if kind=="heading":
            level=int(block.get("level",1)); fs={1:20,2:16,3:14}.get(level,20)
            runs=[dict(r, bold=True, size=r.get("size",fs)) for r in runs] or [{"text":"" ,"bold":True,"size":fs}]
        draw_runs(runs,block.get("align"))
        y-=float(block.get("spacing",settings.get("paragraphSpacing",8)))*.35
    if commands or not pages: pages.append(commands)
    if settings.get("pageNumbers"):
        for page_no,page_commands in enumerate(pages,1):
            label=f"{page_no}"
            page_commands.append(f"BT /TR 9 Tf {pw/2-3:.2f} {max(18,bottom/2):.2f} Td ({label}) Tj ET")
    writer=PDFWriter()
    fonts={}
    for key,name in (("TR","Times-Roman"),("TB","Times-Bold"),("TI","Times-Italic"),("TBI","Times-BoldItalic"),("HR","Helvetica"),("HB","Helvetica-Bold"),("HI","Helvetica-Oblique"),("HBI","Helvetica-BoldOblique"),("CR","Courier"),("CB","Courier-Bold"),("CI","Courier-Oblique"),("CBI","Courier-BoldOblique")):
        fonts[key]=writer.add(f"<< /Type /Font /Subtype /Type1 /BaseFont /{name} /Encoding /WinAnsiEncoding >>")
    # Add JPEG image XObjects and reference them by their assigned resource keys.
    for key,(iw,ih,raw) in images.items():
        obj=writer.add(f"<< /Type /XObject /Subtype /Image /Width {iw} /Height {ih} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(raw)} >>\nstream\n".encode()+raw+b"\nendstream")
        writer.images[key]=obj
    # Use PDFWriter's normal page builder, preserving preallocated image object references.
    data=writer.build(pages,fonts,pw,ph)
    Path(output).write_bytes(data)
    return output
