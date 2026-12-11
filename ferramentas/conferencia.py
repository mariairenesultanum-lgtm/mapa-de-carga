"""Leitura do relatório 'Mapa de carga · Registro fotográfico e conferência' (Ambipar e similares)."""
import re,subprocess,os
from PIL import Image
def _t(pdf,pg,box=None):
    a=['pdftotext','-f',str(pg),'-l',str(pg)]
    if box: a+=['-x',str(box[0]),'-y',str(box[1]),'-W',str(box[2]),'-H',str(box[3])]
    return subprocess.run(a+[pdf,'-'],capture_output=True,text=True).stdout
def pallets_relacao(pdf):
    for pg in range(1,6):
        t=_t(pdf,pg)
        if 'Relação de pallets' in t:
            seg=t.split('Relação de pallets',1)[1].split('Observações',1)[0]
            seg=re.sub(r'total:\s*\d+\s*pallet\(s\)','',seg)
            return list(dict.fromkeys(re.findall(r'\b(\d{3,5})\b',seg)))
    return []
def _caixas(pdf,pg):
    """Uma caixa por registro: da linha 'Registro N' anterior (na mesma coluna) até a deste registro.
    Serve para o relatório antigo (4 quadrantes fixos) e o novo (cartões mais altos)."""
    bb=subprocess.run(['pdftotext','-f',str(pg),'-l',str(pg),'-bbox',pdf,'-'],capture_output=True,text=True).stdout
    ws=[(float(a),float(b),float(c)) for a,b,c in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">Registro</word>',bb)]
    if not ws: return [(0,60,297,365),(298,60,297,365),(0,425,297,365),(298,425,297,365)]
    out=[]
    for col in (0,1):
        ys=sorted(y2 for x,y1,y2 in ws if (x>=298)==bool(col))
        top=62
        for y2 in ys:
            out.append((y2,col,(298*col,int(top),297,int(y2+3-top))));top=y2+4
    return [b for _,_,b in sorted(out)]
def registros(pdf,fotos_dir):
    os.makedirs(fotos_dir,exist_ok=True)
    N=int(re.search(r'Pages:\s+(\d+)',subprocess.run(['pdfinfo',pdf],capture_output=True,text=True).stdout).group(1))
    out=[]
    for pg in range(1,N+1):
        full=_t(pdf,pg)
        if 'Registro ' not in full or not ('Setor:' in full or 'Nível:' in full or '· REGISTROS' in full): continue
        hd=re.search(r'^(.*?)\s*·\s*REGISTROS',full,re.M)
        setor_pg={'CONVÉS':'Convés','CASTELO DE PROA':'Castelo de proa'}.get(hd.group(1).strip().upper(),hd.group(1).strip().title()) if hd else ''
        recs=[]
        for (x,y,w,h) in _caixas(pdf,pg):
            body=_t(pdf,pg,(x,y,w,h))
            m=re.search(r'Registro (\d+) · ([A-ZÇÃÉ]+)',body)
            if not m: continue
            lines=[l.strip() for l in body[:m.start()].split('\n') if l.strip()]
            i=next(k for k,l in enumerate(lines) if l.startswith('Nota fiscal') or l.startswith('Tipo'))
            d={'reg':int(m.group(1)),'status':m.group(2).title(),'cliente':lines[i-1],'obs':'','nf':'','tipo':'','qtd':None,'unid':'','cond':'','setor':setor_pg,'nivel':'','pallets_obs':[]}
            for l in lines[i:]:
                if l.startswith('Nota fiscal:'): d['nf']=l.split(':',1)[1].strip()
                elif l.startswith('Tipo:'): d['tipo']=l.split(':',1)[1].strip()
                elif l.startswith('Manifesto:'):
                    mm=re.search(r'Manifesto:\s*(\d+).*Conferido:\s*(\d+)\s*(\S*)',l)
                    if mm: d['manif']=int(mm.group(1));d['qtd']=int(mm.group(2));d['unid']=mm.group(3).replace('(s)','')
                elif l.startswith('Condição:'): d['cond']=l.split(':',1)[1].strip()
                elif l.startswith('Setor:'): d['setor']=l.split(':',1)[1].strip()
                elif l.startswith('Nível:'): d['nivel']=l.split(':',1)[1].strip()
                else:
                    d['obs']=(d['obs']+' · ' if d['obs'] else '')+l
                    if re.fullmatch(r'(Pallet\s*)?\d{4}(\s*/\s*\d{4})*',l.strip()): d['pallets_obs']+=re.findall(r'\d{4}',l)
            recs.append(d)
        tmp=os.path.join(fotos_dir,f'_raw{pg:03d}')
        subprocess.run(['pdfimages','-f',str(pg),'-l',str(pg),'-j',pdf,tmp],check=True)
        files=sorted(f for f in os.listdir(fotos_dir) if f.startswith(f'_raw{pg:03d}'))
        files=[f for f in files if Image.open(os.path.join(fotos_dir,f)).mode!='L']
        for i,d in enumerate(recs):
            if i<len(files):
                im=Image.open(os.path.join(fotos_dir,files[i])).convert('RGB');im.thumbnail((1000,1000))
                fn=os.path.join(fotos_dir,f'r{d["reg"]:03d}.jpg');im.save(fn,'JPEG',quality=68,optimize=True,progressive=True);d['foto']=os.path.basename(fn)
        for f in os.listdir(fotos_dir):
            if f.startswith('_raw'): os.remove(os.path.join(fotos_dir,f))
        for d in recs:
            if d['nf'].startswith('Tipo:'): d['tipo']=d['tipo'] or d['nf'].split(':',1)[1].strip();d['nf']='-'
            if d['unid']=='big': d['unid']='big bag'
        out.extend(recs)
    return out
