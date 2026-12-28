"""Independent, dependency-free AcroForm report for the academic viewer."""
import json
import math
import re
from datetime import date
from pathlib import Path

W,H=595,842
NAVY="0.08 0.15 0.23"
TEAL="0.08 0.39 0.43"
GRAY="0.31 0.38 0.43"
PALE="0.95 0.97 0.98"
LINE="0.72 0.79 0.82"

def encoded(s):
    return "<"+str(s).encode("cp1252","replace").hex()+">"

def value(s):
    return "<FEFF"+str(s).encode("utf-16-be").hex()+">"

class PDF:
    def __init__(self):
        self.objects=[]
        self.catalog=self.reserve();self.pages=self.reserve()
        self.font=self.add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        self.bold=self.add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        self.fields=[];self.page_ids=[]
    def reserve(self):
        self.objects.append(None);return len(self.objects)
    def put(self,n,body):
        self.objects[n-1]=body.encode("ascii") if isinstance(body,str) else body
    def add(self,body):
        n=self.reserve();self.put(n,body);return n
    def stream(self,body,extra=""):
        if isinstance(body,str):body=body.encode("ascii")
        return self.add(f"<< /Length {len(body)} {extra} >>\nstream\n".encode()+body+b"\nendstream")
    def finish(self):
        refs=lambda items:" ".join(f"{i} 0 R" for i in items)
        self.put(self.pages,f"<< /Type /Pages /Count {len(self.page_ids)} /Kids [{refs(self.page_ids)}] >>")
        self.put(self.catalog,f"<< /Type /Catalog /Pages {self.pages} 0 R /AcroForm << /Fields [{refs(self.fields)}] /DR << /Font << /Helv {self.font} 0 R >> >> /DA (/Helv 10 Tf {NAVY} rg) /NeedAppearances false /SigFlags 1 >> >>")
        out=bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n");offsets=[0]
        for i,obj in enumerate(self.objects,1):
            offsets.append(len(out));out.extend(f"{i} 0 obj\n".encode()+obj+b"\nendobj\n")
        xref=len(out);out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
        for offset in offsets[1:]:out.extend(f"{offset:010d} 00000 n \n".encode())
        out.extend(f"trailer\n<< /Size {len(offsets)} /Root {self.catalog} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
        return bytes(out)

def text_cmd(x,y,s,size=10,font="Helv",color=NAVY):
    return f"BT /{font} {size} Tf {color} rg 1 0 0 1 {x:.2f} {y:.2f} Tm {encoded(s)} Tj ET\n"

class Page:
    def __init__(self,pdf,n):
        self.pdf=pdf;self.id=pdf.reserve();pdf.page_ids.append(self.id)
        self.draw=[];self.annots=[];self.images=[]
        self.rect(0,0,W,7,TEAL)
        self.text(36,37,"KURIMOTO NAVIGATOR",19,True,TEAL)
        self.text(36,55,"Informe académico de navegación bronquial virtual",11)
        self.text(485,35,f"{n} / 2",10,False,GRAY)
        self.rect(36,66,523,1,LINE)
        self.rect(36,806,523,1,LINE)
        self.text(36,820,"Investigación y docencia · No validado para uso clínico.",8,False,GRAY)
        self.text(479,820,"v0.10.10",8,False,GRAY)
    def rect(self,x,t,w,h,fill):
        self.draw.append(f"{fill} rg {x} {H-t-h} {w} {h} re f\n")
    def text(self,x,t,s,size=10,bold=False,color=NAVY):
        self.draw.append(text_cmd(x,H-t,s,size,"Bold" if bold else "Helv",color))
    def section(self,t,s):
        self.text(36,t,s,12,True,TEAL)
    def field(self,key,label,x,t,w,h,initial="",multi=False,signature=False):
        self.text(x,t,label,9,True,GRAY)
        top=t+6;y=H-top-h
        initial=str(initial)
        # Visible appearance in viewers even before form editing.
        ap=f"q {PALE} rg 0 0 {w} {h} re f {LINE} RG 0.7 w 0.4 0.4 {w-0.8} {h-0.8} re S 2 2 {w-4} {h-4} re W n\n"
        if initial:
            for i,line in enumerate(initial.splitlines()):
                if 5+12*(i+1)>h:break
                ap+=text_cmd(6,h-14-i*12,line)
        ap+="Q\n"
        appearance=self.pdf.stream(ap,f"/Type /XObject /Subtype /Form /BBox [0 0 {w} {h}] /Resources << /Font << /Helv {self.pdf.font} 0 R >> >>")
        opts=f"/FT /Sig" if signature else f"/FT /Tx /Ff {4096 if multi else 0} /V {value(initial)} /DV {value(initial)} /DA (/Helv 10 Tf {NAVY} rg)"
        obj=self.pdf.add(f"<< /Type /Annot /Subtype /Widget {opts} /T ({key}) /TU {value(label)} /P {self.id} 0 R /Rect [{x} {y} {x+w} {y+h}] /F 4 /MK << /BG [{PALE}] /BC [{LINE}] >> /BS << /W 0.7 /S /S >> /AP << /N {appearance} 0 R >> >>")
        self.annots.append(obj);self.pdf.fields.append(obj)
    def image(self,folder,src,x,t,w,h):
        if not isinstance(src,str) or not re.fullmatch(r"frames/[A-Za-z0-9_-]+\.jpg",src):return False
        path=(folder/src).resolve()
        if path.parent!=(folder/"frames").resolve() or not path.is_relative_to(folder):return False
        try:
            data=path.read_bytes();iw,ih,channels=jpeg_info(data)
            if channels not in (1,3) or len(data)>5_000_000:return False
        except (OSError,ValueError,IndexError):return False
        name=f"Im{len(self.images)}"
        ref=self.pdf.stream(data,f"/Type /XObject /Subtype /Image /Width {iw} /Height {ih} /ColorSpace /Device{'RGB' if channels==3 else 'Gray'} /BitsPerComponent 8 /Filter /DCTDecode")
        self.images.append((name,ref))
        scale=min(w/iw,h/ih);rw,rh=iw*scale,ih*scale
        self.rect(x,t,w,h,NAVY)
        self.draw.append(f"q {rw:.2f} 0 0 {rh:.2f} {x+(w-rw)/2:.2f} {H-t-h+(h-rh)/2:.2f} cm /{name} Do Q\n")
        return True
    def end(self):
        ref=self.pdf.stream("".join(self.draw))
        anns=" ".join(f"{a} 0 R" for a in self.annots)
        images=" ".join(f"/{name} {i} 0 R" for name,i in self.images)
        self.pdf.put(self.id,f"<< /Type /Page /Parent {self.pdf.pages} 0 R /MediaBox [0 0 {W} {H}] /Resources << /Font << /Helv {self.pdf.font} 0 R /Bold {self.pdf.bold} 0 R >> /XObject << {images} >> >> /Contents {ref} 0 R /Annots [{anns}] >>")

def jpeg_info(d):
    if d[:2]!=b"\xff\xd8":raise ValueError("JPEG")
    i=2
    while i+4<len(d):
        if d[i]!=255:raise ValueError("JPEG marker")
        while d[i]==255:i+=1
        marker=d[i];i+=1
        n=int.from_bytes(d[i:i+2],"big")
        if marker in (192,193,194):
            return int.from_bytes(d[i+5:i+7],"big"),int.from_bytes(d[i+3:i+5],"big"),d[i+7]
        if n<2:raise ValueError("JPEG length")
        i+=n
    raise ValueError("JPEG dimensions")

def metric(number):
    if not isinstance(number,(int,float)) or isinstance(number,bool) or not math.isfinite(number) or number<0:return "No disponible"
    return f"{number:.1f} mm"

def generate_report(folder, example=False):
    folder=Path(folder).resolve()
    d=json.loads((folder/"viewer_data.json").read_text(encoding="utf-8"))
    frames=d.get("frames",[]);maps=d.get("maps",[])
    if not isinstance(frames,list) or not frames or not isinstance(maps,list):raise ValueError("Datos del visor")
    pdf=PDF();p=Page(pdf,1)
    if example:p.text(36,78,"EJEMPLO SINTÉTICO · Sin datos de pacientes",8,True,GRAY)
    p.section(88,"Identificación del paciente")
    p.field("nombres","Nombres",36,108,254,24)
    p.field("apellidos","Apellidos",305,108,254,24)
    p.field("documento","Documento de identificación",36,153,254,24)
    p.field("nacimiento","Fecha de nacimiento (DD/MM/AAAA)",305,153,254,24)
    p.field("aseguradora","Aseguradora / EPS",36,198,254,24)
    p.field("fecha_informe","Fecha del informe (DD/MM/AAAA)",305,198,254,24,date.today().strftime("%d/%m/%Y"))
    p.section(255,"Contexto y revisión tomográfica")
    p.field("indicacion","Indicación del análisis",36,275,523,48,multi=True)
    p.field("diana","Diana: localización, características y dimensiones en TC",36,344,523,58,multi=True)
    p.field("bronchus_sign","Relación bronquio-diana / signo del bronquio (revisión en TC)",36,423,523,45,multi=True)
    p.section(505,"Resultados geométricos de la ruta candidata")
    p.field("longitud","Longitud de la ruta",36,525,165,28,metric(d.get("length")))
    p.field("distancia","Distancia residual a la diana",215,525,169,28,metric(d.get("distance")))
    p.field("estaciones","Estaciones candidatas",398,525,161,28,str(len(maps)))
    p.text(36,575,"Valores generados por el algoritmo; editarlos no modifica el análisis original.",8,False,GRAY)
    p.field("ruta_anatomica","Ruta anatómica y nomenclatura revisada por el operador",36,598,523,64,multi=True)
    p.field("calidad","Calidad de segmentación, continuidad y limitaciones del trazado",36,684,523,67,multi=True)
    p.end()

    p=Page(pdf,2)
    if example:p.text(36,78,"EJEMPLO SINTÉTICO · Sin datos de pacientes",8,True,GRAY)
    p.section(88,"Evidencia visual de la ruta")
    # Sample the original virtual frames; no image reconstruction or identifiers.
    indices=[0,len(frames)//2,len(frames)-1] if len(frames)>=3 else list(range(len(frames)))
    labels=["Inicio","Trayecto intermedio","Última vista disponible"] if len(indices)==3 else ["Inicio","Última vista disponible"][:len(indices)]
    for j,(i,label) in enumerate(zip(indices,labels)):
        f=frames[i];x=36+j*177
        if not p.image(folder,f.get("src"),x,100,169,125):
            p.rect(x,100,169,125,PALE);p.text(x+10,164,"Vista no disponible",10)
        p.text(x,239,label,9,True)
        p.text(x,252,"Avance: "+metric(f.get("mm")),8,False,GRAY)
    p.text(36,270,"Vistas virtuales de la máscara; no corresponden a imágenes broncoscópicas reales.",8,False,GRAY)
    p.section(292,"Estaciones y valoración académica")
    support=sum(1 for m in maps if isinstance(m,dict) and m.get("support_planes",0) in (1,2,3,4,5))
    p.field("revision_estaciones","Estaciones candidatas, referencias y variantes anatómicas",36,312,523,66,
            f"Estaciones generadas: {len(maps)}. Con apoyo geométrico en 1-5 planos: {support}.\nRevisar y documentar correspondencia en la TC.",multi=True)
    p.field("concepto","Concepto del neumólogo responsable",36,399,523,88,multi=True)
    p.field("limitaciones","Limitaciones adicionales y observaciones",36,508,523,62,multi=True)
    p.text(36,599,"Las propuestas geométricas requieren confirmación del operador en la TC.",9,False,GRAY)
    p.text(36,613,"No usar para guiar biopsias, broncoscopias ni decisiones asistenciales.",9,False,GRAY)
    p.section(638,"Neumólogo responsable del análisis")
    p.field("neumologo","Nombre y apellidos",36,658,330,26)
    p.field("registro_medico","Registro médico",380,658,179,26)
    p.field("firma_electronica","Firma electrónica / digital (lector PDF compatible)",36,709,523,59,signature=True)
    p.text(36,791,"Campo de firma sin firmar; complete y revise el informe antes de firmarlo.",8,False,GRAY)
    p.end()
    return pdf.finish()
