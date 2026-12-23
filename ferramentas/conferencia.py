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
def pallets_desenho(pdf):
    """Pallets citados pelo número nas tabelas do desenho por camada ('5723  Convés  2º  Col. ...')."""
    t=subprocess.run(['pdftotext','-layout',pdf,'-'],capture_output=True,text=True).stdout
    return {a:b.strip() for a,b in re.findall(r'^\s*(\d{4})\s{2,}(\S.*?)\s{2,}\dº\s+Col\.',t,re.M)}
def pallets_total(pdf):
    """Total declarado na relação de pallets (a lista pode vir cortada no fim da página)."""
    m=re.search(r'Relação de pallets\s*—\s*total:\s*(\d+)',_t(pdf,2));return int(m.group(1)) if m else None
def pallets_tabuleiro(pdf,layout='ambipar'):
    """Relatório novo do Ambipar: páginas 'NÍVEL n' com um tabuleiro de 20 x 8 quadrados sobre o convés inteiro (popa à esquerda, lado esquerdo em cima).
    A coluna 'Setor' dessas páginas vem sempre 'Convés 1' e não serve; a posição sai de onde o número do pallet está no tabuleiro.
    Os limites das posições são os do desenho do convés (as de vante, junto ao castelo, são mais compridas)."""
    import fitz
    LIM=[74/384,143/384,212/384,280/384]   # medidas do desenho: junto ao casario | meio-ré | meio | meio-vante | junto ao castelo
    out={}
    doc=_DOC.setdefault(pdf,fitz.open(pdf))
    for pg in doc:
        if not re.search(r'^NÍVEL \d',pg.get_text(),re.M): continue
        q=[x['rect'] for x in pg.get_drawings() if x['rect'].width>400 and 80<x['rect'].height<300]
        if not q: continue
        q=q[0]
        for w in pg.get_text('words'):
            cx,cy=(w[0]+w[2])/2,(w[1]+w[3])/2
            if not re.fullmatch(r'\d{4}',w[4]) or not (q.x0<cx<q.x1 and q.y0<cy<q.y1): continue
            if layout=='portovale': out[w[4]]='Convés';continue   # Porto Vale: o tabuleiro (25 x 5) é o convés inteiro, sem divisões
            sec=sum((cx-q.x0)/q.width>l for l in LIM)
            out[w[4]]=f'Convés {2*sec+(1 if (cy-q.y0)/q.height<.5 else 2)}'
    return out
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
def _fotos_por_posicao(pdf,pg,recs,fotos_dir):
    import fitz
    doc=_DOC.setdefault(pdf,fitz.open(pdf));page=doc[pg-1]
    imgs=[]
    for info in page.get_image_info(xrefs=True):
        x0,y0,x1,y1=info['bbox']
        if info['xref'] in _comum(doc) or (x1-x0)>400: continue   # desenho do convés repetido em todas as páginas
        imgs.append(((x0+x1)/2,(y0+y1)/2,info['xref']))
    usados=set()
    for d in recs:
        x,y,w,h=d.pop('_box')
        cand=[im for im in imgs if x<=im[0]<x+w and y-20<=im[1]<=y+h and im[2] not in usados]
        if len(cand)!=1:
            d['foto_aviso']=f'{len(cand)} fotos na área do registro';
            if not cand: continue
        cand.sort(key=lambda im:im[1]);xr=cand[0][2];usados.add(xr)
        pix=fitz.Pixmap(doc,xr)
        if pix.n-pix.alpha>=4: pix=fitz.Pixmap(fitz.csRGB,pix)
        tmp=os.path.join(fotos_dir,'_x.png');pix.save(tmp)
        im=Image.open(tmp).convert('RGB');im.thumbnail((1000,1000))
        fn=os.path.join(fotos_dir,f'r{d["reg"]:03d}.jpg');im.save(fn,'JPEG',quality=68,optimize=True,progressive=True);d['foto']=os.path.basename(fn);os.remove(tmp)
_DOC={};_COM={}
def _comum(doc):
    if id(doc) not in _COM:
        from collections import Counter
        c=Counter(i['xref'] for p in doc for i in p.get_image_info(xrefs=True))
        _COM[id(doc)]={x for x,n in c.items() if n>3}
    return _COM[id(doc)]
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
            i=next(k for k,l in enumerate(lines) if re.match(r'(Nota fiscal|Tipo|Manifesto|Nível|Condição|Setor)\b.*:',l))  # relatório novo pode vir sem nota fiscal e tipo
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
            d['_box']=(x,y,w,h);recs.append(d)
        # foto de cada registro pela POSIÇÃO na página (a página também traz o desenho do convés, que não é foto de carga)
        _fotos_por_posicao(pdf,pg,recs,fotos_dir)
        for d in recs:
            if d['nf'].startswith('Tipo:'): d['tipo']=d['tipo'] or d['nf'].split(':',1)[1].strip();d['nf']='-'
            if d['unid']=='big': d['unid']='big bag'
        out.extend(recs)
    return out
