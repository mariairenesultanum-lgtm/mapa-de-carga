"""Leitura dos manifestos de carga (PDF do sistema) de uma viagem."""
import os,re,subprocess
def ler(pasta):
    out=[]
    for root,_,files in os.walk(pasta):
        for f in sorted(files):
            if not f.lower().endswith('.pdf'): continue
            p=os.path.join(root,f)
            t=subprocess.run(['pdftotext','-layout',p,'-'],capture_output=True,text=True).stdout
            num=re.search(r'N[ºo°]\s*(\d{4,})',t)
            tom=re.search(r'Tomador do Servi[çc]o:\s*(.*?)\s{2,}CNPJ',t)
            fan=re.search(r'Nome de Fantasia\.*:\s*(.*?)\s{2,}',t)
            tot=re.search(r'Totais\s+([\d.,]+)',t)
            vols=None
            if tot:
                try: vols=float(tot.group(1).replace('.','').replace(',','.'))
                except ValueError: pass
            itens=[]
            corpo=t.split('Valor Frete',1)[-1].split('Totais',1)[0]
            for m in re.finditer(r'^\s*\d+\s{2,}(.+?)\s+(?:(VOL|UND|UN|CX|PCT|KG|PC|FD|SC|LT|PAL)\s+)?([\d.]*\d,\d\d)\s',corpo,re.M):
                itens.append({'desc':m.group(1).strip(),'qtd':float(m.group(3).replace('.','').replace(',','.'))})
            notas=sorted(set(x for l in re.findall(r'Nota\(s\):\s*(.*)',t) for x in re.findall(r'\d{2,}',l)))
            nome=(tom.group(1).strip() if tom else re.sub(r'_VG\d+.*','',f))
            out.append({'arquivo':p,'nome_arquivo':f,'num':num.group(1) if num else '','tomador':nome,
                        'fantasia':fan.group(1).strip() if fan else '','vols':vols,'itens':itens,'notas':notas,'paginas':int(re.search(r'Pages:\s+(\d+)',subprocess.run(['pdfinfo',p],capture_output=True,text=True).stdout).group(1))})
    return out
