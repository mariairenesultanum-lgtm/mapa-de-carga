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
            return re.findall(r'\b(\d{3,5})\b',seg)
    return []
def registros(pdf,fotos_dir):
    os.makedirs(fotos_dir,exist_ok=True)
    N=int(re.search(r'Pages:\s+(\d+)',subprocess.run(['pdfinfo',pdf],capture_output=True,text=True).stdout).group(1))
    out=[]
    for pg in range(1,N+1):
        full=_t(pdf,pg)
        if 'Registro ' not in full or 'Setor:' not in full: continue
        recs=[]
        for (x,y) in [(0,60),(298,60),(0,425),(298,425)]:
            body=_t(pdf,pg,(x,y,297,365))
            m=re.search(r'Registro (\d+) · ([A-ZÇÃÉ]+)',body)
            if not m: continue
            lines=[l.strip() for l in body[:m.start()].split('\n') if l.strip()]
            i=next(k for k,l in enumerate(lines) if l.startswith('Nota fiscal') or l.startswith('Tipo'))
            d={'reg':int(m.group(1)),'status':m.group(2).title(),'cliente':lines[i-1],'obs':'','nf':'','tipo':'','qtd':None,'unid':'','cond':'','setor':''}
            for l in lines[i:]:
                if l.startswith('Nota fiscal:'): d['nf']=l.split(':',1)[1].strip()
                elif l.startswith('Tipo:'): d['tipo']=l.split(':',1)[1].strip()
                elif l.startswith('Manifesto:'):
                    mm=re.search(r'Manifesto:\s*(\d+).*Conferido:\s*(\d+)\s*(\S+)',l)
                    if mm: d['manif']=int(mm.group(1));d['qtd']=int(mm.group(2));d['unid']=mm.group(3).replace('(s)','')
                elif l.startswith('Condição:'): d['cond']=l.split(':',1)[1].strip()
                elif l.startswith('Setor:'): d['setor']=l.split(':',1)[1].strip()
                else: d['obs']=(d['obs']+' · ' if d['obs'] else '')+l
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
        out.extend(recs)
    return out
