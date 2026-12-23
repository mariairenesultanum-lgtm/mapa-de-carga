#!/usr/bin/env python3
"""Gera uma viagem nova para o site Mapa de Carga da Além Mar.
Uso: python3 nova_viagem.py --navio ALRO --viagem 60/2026 --data "07/12/2026" --chegada 2026-12-07 \
       --rota "Natal x Fernando de Noronha" --mapa MAPA.pdf --pallets P1.pdf P2.pdf ... \
       --site /caminho/do/site --senha SENHA [--nota "texto"]...
Lê o mapa de carga e as folhas dos pallets (formato Base 1 e formato Garajal/Word),
junta por cliente, criptografa (AES-GCM, PBKDF2-SHA256) e atualiza viagens/viagens.json."""
import argparse,base64,json,os,re,subprocess,unicodedata
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
ITER=250000
def txt(pdf): return subprocess.run(['pdftotext','-layout',pdf,'-'],capture_output=True,text=True,check=True).stdout
def n(s): return re.sub(r'\s+',' ',''.join(c for c in unicodedata.normalize('NFD',s.upper()) if unicodedata.category(c)!='Mn').replace('.',' ')).strip()
R=[]  # lista de clientes carregada de clientes.json, criptografada com a senha (padrão terminado em espaço = palavra inteira: 'JULIA ' não pega JULIANA)
SUF=r'\s+(LTDA?\.?|LT|LTD|EIRELI|ME|S/?A|-\s*ME.*)$'
def canon(raw,unk):
    x=n(raw)
    for c,pats in R:
        if any(p in x+' ' for p in pats): return c
    unk.add(raw)
    s=re.sub(r'\s+',' ',raw).strip()
    for _ in range(3): s=re.sub(SUF,'',s,flags=re.I).strip(' -')
    if not s.isupper(): return s
    w=s.title().split(' ')
    return ' '.join(x.lower() if i and x.lower() in ('de','da','do','das','dos','e') else x for i,x in enumerate(w))
def parse_base1(page,pal):
    lines=page.splitlines()
    for i,l in enumerate(lines):
        if l.strip().startswith('BASE') and 'PALETE' in l and i+1<len(lines):
            m=re.match(r'\s*\d+\s+\d+\s+(\d\d/\d\d/\d{4})\s+(\d+)\s+(.*)',lines[i+1])
            if m: break
    else: return False
    num,prod=m.group(2),m.group(3).strip()
    cl=[];started=False
    for l in lines:
        if l.startswith('CLIENTE'): started=True; continue
        if not started: continue
        if l.strip().startswith('Responsavel'): break
        c=re.match(r'^(\S.*?)?\s{2,}(\d+)\s+(\d\d/\d\d/\d{4})(?:\s+(.*))?$',l)
        if c:
            cl.append({'cliente':(c.group(1) or '').strip() or 'Sem nome na folha (conferir)','vols':int(c.group(2)),'docs':(c.group(4) or '').strip().rstrip(';')})
        elif cl and l.strip().endswith(';'):
            cl[-1]['docs']=(cl[-1]['docs']+';'+l.strip().rstrip(';')).strip(';')
    tot=re.search(r'VOLS PALETE:\s*(\d+)',page)
    if num in pal: pal[num]['clientes']+=cl
    else: pal[num]={'produtos':prod,'clientes':cl,'total':int(tot.group(1)) if tot else None,'virtual':'VIRTUAL' in page}
    return True
def parse_word(text,pal):
    for bl in re.split(r'(?=N[ºo°]\s*DO PALLET:)',text)[1:]:
        m=re.match(r'N[ºo°]\s*DO PALLET:\s*(\d+)\s+PRODUTOS:\s*(.*)',bl)
        if not m: continue
        num,prod=m.group(1),m.group(2).strip()
        lines=bl.splitlines(); st=next((i for i,l in enumerate(lines) if 'VOLUMES' in l),0)+1
        cl=[];tot=None
        for l in lines[st:]:
            s=l.strip()
            if not s or s.startswith('EXCLUSIVO'): continue
            if s.startswith('TOTAL'):
                d=re.findall(r'\d+',s); tot=int(d[0]) if d else None; break
            c=re.match(r'^(.*?)\s{2,}(\d+)$',s)
            if c: cl.append({'cliente':c.group(1).strip(),'vols':int(c.group(2)),'docs':''})
            elif cl: cl[-1]['cliente']+=' '+s
        pal[num]={'produtos':prod,'clientes':cl,'total':tot}
LOCS={'PORAO DA FRENTE':'frente','PORAO DO MEIO':'meio','PORAO POPA':'porao_popa','PORAO DA POPA':'porao_popa','PORAO DE POPA':'porao_popa','REFRIGERADA':'refrigerada','CAMARA REFRIGERADA':'refrigerada','CONVES SUPERIOR':'superior','CONVES DIREITO':'direito','CONVES ESQUERDO':'esquerdo','TEJUPA':'tejupa','POPA':'popa','CONVES POPA':'popa','CONTAINER CONGELADO':'container_congelado','CAMARA DE CONGELADOS':'container_congelado','CAMARA CONGELADOS':'container_congelado','CAMARA RESFRIADA':'refrigerada','CAMARA DE RESFRIADOS':'refrigerada','CONVES':'conves_sl','LOCAL NAO INFORMADO':'sem'}
def parse_mapa(text,pal):
    cur=None;pos={};extra=[]
    for l in text.splitlines():
        s=re.sub(r'^[^A-Z0-9]+','',l.strip())
        if n(s) in LOCS: cur=LOCS[n(s)];continue
        if not s or not cur: continue
        m=re.search(r'PALLET\s+(\d+)\s*[-–]?\s*(.*)',s)
        if m:
            num=m.group(1)
            if len(num)>3 and num.startswith('00'): num=num[1:]
            if len(num)<3: num=num.zfill(3)
            if num in pal and pos.get(num,cur)!=cur:  # mesmo nº em duas áreas: fica na primeira e a outra aparece como repetida
                extra.append({'loc':cur,'pallet':num,'desc':re.sub(r'\s+',' ',m.group(2)).strip(' –-'),'repetido':pos[num]});continue
            pos[num]=cur
            if num not in pal: extra.append({'loc':cur,'pallet':num,'desc':re.sub(r'\s+',' ',m.group(2)).strip(' –-')})
        else: extra.append({'loc':cur,'pallet':None,'desc':re.sub(r'\s+',' ',s)})
    return pos,extra
def extra_clients(desc):
    m=re.search(r'[–-]\s*([^–-]+)$',desc)
    if m and re.search(r'\sE\s',n(m.group(1))):
        parts=[extra_client('– '+p) for p in re.split(r'\s+E\s+',m.group(1).strip())]
        if all(p in {c for c,_ in R} for p in parts): return parts
    c=extra_client(desc);return [c] if c else []
def extra_client(desc):
    x=n(desc)
    if re.search(r'CLIENTE\w*\s+DIVER',x): return None
    for c,pats in R:
        if any(p in x+' ' for p in pats): return c
    m=re.search(r'[–-]\s*([^–-]+)$',desc)  # nome depois do último travessão
    return canon(m.group(1).strip(),set()) if m and 'PALLET' not in n(m.group(1)) else None
def unify(data):
    """Folhas cortam o nome em ~30 letras: junta 'MARTA IRIS DA SILVA TOMAS DE A' com 'Marta Iris da Silva Tomas de Aquino'."""
    refs=[]
    for p in data['pallets']: refs+=p['cl']
    refs+=data.get('registros',[])+data.get('manifestos',[])
    names={x['c'] for x in refs}|{e['cliente'] for e in data['extras'] if e.get('cliente')}
    key=lambda s:re.sub(r'[^A-Z0-9]','',n(s))
    known={c for c,_ in R}
    mp={}
    for a_ in names:
        if a_ in known: continue
        ka=key(a_)
        igual=sorted(b_ for b_ in names if key(b_)==ka)  # só muda acento/caixa: usa um nome só
        if len(igual)>1:
            if a_!=igual[-1]: mp[a_]=igual[-1]
            continue
        if len(ka)<12: continue
        longer=[b_ for b_ in names if b_!=a_ and key(b_).startswith(ka) and len(key(b_))>len(ka)]
        if len(longer)==1: mp[a_]=longer[0]
    for x in refs:
        if x['c'] in mp: x['c']=mp[x['c']]
    for e in data['extras']:
        if e.get('cliente') in mp: e['cliente']=mp[e['cliente']]
        if e.get('clientes'): e['clientes']=[mp.get(z,z) for z in e['clientes']]
    return mp
# Ambipar 440: convés principal em 10 posições (planta da conferência: ímpares do lado esquerdo, pares do direito, da popa para a proa) + castelo de proa.
# No site aparece só o nome da posição, sem o número da área, para não confundir com número de pallet ou quantidade.
_COL=['junto ao casario','meio-ré','meio','meio-vante','junto ao castelo']
SETOR_NOME={f'c{i}':('Convés esquerdo' if i%2 else 'Convés direito')+' · '+_COL[(i-1)//2] for i in range(1,11)}
SETOR_NOME.update({'castelo':'Castelo de proa','conves':'Convés','pv_proa':'Proa',**{f'pv_porao{i}':f'Porão {i}' for i in range(1,6)}})
def setor_loc(setor):
    x=n(setor or '')
    m=re.fullmatch(r'CONVES\s*(\d{1,2})',x)
    if m and 1<=int(m.group(1))<=10: return 'c'+m.group(1).lstrip('0')
    m=re.fullmatch(r'PORAO\s*0?([1-5])',x)  # Porto Vale XXI
    if m: return 'pv_porao'+m.group(1)
    if x in ('PROA','PORAO DA PROA'): return 'pv_proa'
    if x.startswith('CASTELO'): return 'castelo'
    if x=='CONVES': return 'conves'
    return 'sem'
def _key(pw,salt,it): return PBKDF2HMAC(algorithm=hashes.SHA256(),length=32,salt=salt,iterations=it).derive(pw.encode())
def decrypt(obj,pw):
    d=base64.b64decode
    return json.loads(AESGCM(_key(pw,d(obj['salt']),obj['iter'])).decrypt(d(obj['iv']),d(obj['ct']),None))
def encrypt(obj,pw):
    salt,iv=os.urandom(16),os.urandom(12)
    key=PBKDF2HMAC(algorithm=hashes.SHA256(),length=32,salt=salt,iterations=ITER).derive(pw.encode())
    ct=AESGCM(key).encrypt(iv,json.dumps(obj,ensure_ascii=False).encode(),None)
    e=lambda b:base64.b64encode(b).decode()
    return {'v':1,'iter':ITER,'salt':e(salt),'iv':e(iv),'ct':e(ct)}
def main():
    a=argparse.ArgumentParser()
    a.add_argument('--navio',required=True);a.add_argument('--viagem',required=True);a.add_argument('--data',required=True)
    a.add_argument('--rota',default='Natal x Fernando de Noronha');a.add_argument('--mapa',help='mapa de carga por posição (formato ALRO)');a.add_argument('--conferencia',help='mapa de carga com registro fotográfico e conferência (formato Ambipar)')
    a.add_argument('--pallets',nargs='+',default=[]);a.add_argument('--pallets-json',help='folhas transcritas (JSON) quando o PDF é escaneado');a.add_argument('--mapa-txt',help='texto do mapa já revisado');a.add_argument('--manifestos',help='pasta com os PDFs dos manifestos');a.add_argument('--site',required=True);a.add_argument('--senha',required=True)
    a.add_argument('--chegada',required=True,help='data de chegada no porto, AAAA-MM-DD (barcos com a mesma data abrem juntos)');a.add_argument('--nota',action='append',default=[]);a.add_argument('--json-saida');a.add_argument('--incluir-fora',action='store_true',help='pallets com folha que não estão no mapa entram como local a confirmar');a.add_argument('--extras-json',help='cargas sem número anotadas na conferência: [{setor,desc,cliente}]')
    o=a.parse_args()
    global R
    R=[tuple(x) for x in decrypt(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'clientes.json'))),o.senha)]
    pal={}
    if o.pallets_json:
        for k,v in json.load(open(o.pallets_json)).items():
            pal[k]={'produtos':v['produtos'],'total':v['total'],'clientes':[{'cliente':c[0],'vols':c[1],'docs':''} for c in v['clientes']],'tipo':v.get('tipo')}
    for f in o.pallets:
        t=txt(f)
        if re.search(r'N[ºo°]\s*DO PALLET:',t): parse_word(t,pal)
        else:
            for pg in t.split('\f'): parse_base1(pg,pal)
    regs=[];layout='alro'
    if o.conferencia:
        import sys,tempfile
        sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
        import conferencia
        layout='portovale' if 'PORTO' in n(o.navio) else 'ambipar';tmpf=tempfile.mkdtemp()
        regs=conferencia.registros(o.conferencia,tmpf)
        rel=conferencia.pallets_relacao(o.conferencia)
        tab=conferencia.pallets_tabuleiro(o.conferencia,layout)
        td=conferencia.pallets_total(o.conferencia)
        if td and len(rel)<td: rel+=[k for k in list(pal)+list(tab) if k not in rel]   # relação cortada no fim da página: vale o que está nas folhas e no desenho
        # pallets citados pelo número na anotação do registro (ex.: Porão 3: "5857, 5849, ...")
        for r in regs:
            for k in re.findall(r'\b\d{4}\b',r.get('obs') or ''):
                if (k in pal or k in rel) and k not in tab: tab[k]=r['setor']
        virt=set(re.findall(r'\d{4}',' '.join(re.findall(r'Virtual:\s*\(([^)]*)\)',txt(o.conferencia)))))
        pos={k:'sem' for k in pal if k in rel or pal[k].get('virtual') or o.incluir_fora}
        extra=[]
    else:
        pos,extra=parse_mapa(open(o.mapa_txt).read() if o.mapa_txt else txt(o.mapa),pal)
        for e in extra:
            cs=extra_clients(e['desc']);e['cliente']=cs[0] if cs else None
            if len(cs)>1: e['clientes']=cs
    unk=set();out=[];avisos=[]
    AREA={'frente':'Porão da frente','meio':'Porão do meio','porao_popa':'Porão da popa','refrigerada':'Refrigerada','superior':'Convés superior','direito':'Convés direito','esquerdo':'Convés esquerdo','tejupa':'Tejupá','popa':'Popa','container_congelado':'Container congelado'}
    for e in extra:
        if e.get('repetido'):
            avisos.append(f"Pallet {e['pallet']} aparece em dois lugares no mapa de carga: {AREA.get(e['repetido'],e['repetido'])} e {AREA.get(e['loc'],e['loc'])}. A folha ficou no primeiro; conferir.")
            e['desc']+=f" (nº repetido no mapa: também em {AREA.get(e['repetido'],e['repetido'])}; conferir)"
    for r in regs:
        r['c']=canon(r['cliente'],unk);r['loc']=setor_loc(r['setor']);r['pallets']=[]
        r['setor']=SETOR_NOME.get(r['loc'],r['setor'])  # nome por posição, sem o número da área
        # registro cuja "nota fiscal" é o número de um pallet (ex.: Além Mar Transportes 5621) = foto do pallet inteiro
        if (r['nf'] or '').strip() in pal or (r['nf'] or '').strip() in rel: r['palreg']=(r['nf'] or '').strip()
    if regs:
        for k in rel:
            if k in pal: continue
            hit=[r for r in regs if k in r.get('pallets_obs',[]) or r.get('palreg')==k]
            if hit:
                r=hit[0];r['pallets'].append(k)
                pr=bool(r.get('palreg'))
                extra.append({'loc':r['loc'],'pallet':k,'desc':f"{r.get('tipo') or 'Carga'} – "+('pallet fotografado' if pr else r['cliente'])+f" (registro {r['reg']}, sem folha)",'cliente':None if pr else r['c'],'nivel':r.get('nivel','')})
                if pr: r['c']=f'Pallet {k}'
                for r2 in hit[1:]:
                    if r2.get('palreg')==k and r2['loc']!=r['loc']: avisos.append(f"Pallet {k} (sem folha) aparece em dois setores nas fotos: {r['setor']} e {r2['setor']}. Ficou no primeiro.")
                    if r2.get('palreg')==k: r2['pallets'].append(k);r2['c']=f'Pallet {k}'
            elif k in tab:
                extra.append({'loc':setor_loc(tab[k]),'pallet':k,'desc':'Pallet no desenho do convés, sem folha','cliente':None})
            else:
                extra.append({'loc':'sem','pallet':k,'desc':('Carga solta (pallet virtual)' if k in virt else 'Pallet')+' na lista do mapa, sem posição no desenho e sem folha','cliente':None})
    if o.extras_json:
        for e in json.load(open(o.extras_json)): extra.append({'loc':setor_loc(e['setor']),'pallet':e.get('pallet'),'desc':e['desc'],'cliente':canon(e['cliente'],set()) if e.get('cliente') else None,**({'folha':True} if e.get('pallet') else {'solta':True})})
    def nfs(s): return set(re.findall(r'\d{2,}',s or ''))
    built={}
    for k,v in pal.items():
        cl=[]
        for c in v['clientes']:
            raw=re.sub(r'\s{2,}',' ',re.sub(r'\s+EXCLUSIVO:.*','',c['cliente']))
            cl.append({'c':canon(raw,unk),'raw':raw,'v':c['vols'],'doc':c['docs']})
        built[k]=cl
    if regs:
        # cada registro com foto procura a(s) linha(s) de pallet com a mesma NF
        for r in regs:
            if r.get('palreg'): continue
            rn=nfs(r['nf']);cand=[]
            for k,cl in built.items():
                if k not in pos: continue
                for x in cl:
                    ov=rn&nfs(x['doc'])
                    if ov and (x['c']==r['c'] or any(len(z)>=5 for z in ov)): cand.append((k,x))
            if len(cand)>1:
                eq=[kx for kx in cand if kx[1]['v']==r.get('qtd')]
                cand=eq or cand
            for k,x in cand:
                x['loc']=r['loc'];x.setdefault('regs',[]).append(r['reg'])
                if k not in r['pallets']: r['pallets'].append(k)
        # sem NF numérica (declaração, pedido): mesmo cliente dentro de pallet de carga solta (virtual)
        for r in regs:
            if r['pallets']: continue
            cand=[(k,x) for k,cl in built.items() if k in pos and k not in tab and pal[k].get('virtual') and not re.search('CONGELAD|RESFRIAD',n(pal[k]['produtos'])) for x in cl if x['c']==r['c'] and 'regs' not in x]
            if nfs(r['nf']): cand=[kx for kx in cand if kx[1]['v']==r.get('qtd')]  # tem NF e ela não bate: só liga se a quantidade for igual
            if len(cand)>1: cand=[kx for kx in cand if kx[1]['v']==r.get('qtd')] or cand[:1]
            # relatório sem NF nem quantidade: só liga se o cliente tem uma linha só de carga solta e todas as fotos dele estão no mesmo lugar
            if not nfs(r['nf']) and r.get('qtd') is None:
                todas=[x for k,cl in built.items() if k in pos and k not in tab and pal[k].get('virtual') for x in cl if x['c']==r['c']]
                if len(todas)>1 or len({q['loc'] for q in regs if q['c']==r['c']})>1: cand=[]
            for k,x in cand:
                x['loc']=r['loc'];x.setdefault('regs',[]).append(r['reg']);r['pallets'].append(k)
        for k,cl in built.items():
            if k not in pos or pal[k].get('virtual'): continue
            locs=[x['loc'] for x in cl if 'loc' in x]
            if locs: pos[k]=max(set(locs),key=locs.count)
        # pallet citado pelo número no desenho das camadas do convés
        for k,st in (tab or conferencia.pallets_desenho(o.conferencia)).items():
            if pos.get(k)=='sem' and (k in tab or not pal[k].get('virtual')): pos[k]=setor_loc(st)
        # fotos de pallet inteiro: o pallet e todos os clientes dele ficam no setor da foto
        visto={}
        for r in regs:
            k=r.get('palreg')
            if not k or k not in built: continue
            r['c']=f'Pallet {k}';r['palreg']=True
            if k not in r['pallets']: r['pallets'].append(k)
            if k in visto:
                for x in built[k]: x.setdefault('regs',[]).append(r['reg'])
                if visto[k]['loc']!=r['loc']: avisos.append(f"Pallet {k} aparece em dois setores nas fotos: {visto[k]['setor']} e {r['setor']}. Ficou no primeiro; conferir.")
                continue
            visto[k]=r;pos[k]=r['loc']
            for x in built[k]: x['loc']=r['loc'];x.setdefault('regs',[]).append(r['reg'])
    for k,v in pal.items():
        cl=built[k]
        s=sum(c['v'] for c in cl)
        if v['total'] is not None and s!=v['total'] and k in pos: avisos.append(f'Pallet {k}: soma dos clientes ({s}) diferente do total da folha ({v["total"]}).')
        if v.get('tipo'): out_tipo=v['tipo']
        out.append({**({'tipo':v['tipo']} if v.get('tipo') else {}),'p':k,'prod':v['produtos'].replace(',',', ').replace('/',' / ').title(),'loc':pos.get(k,'sem'),'tot':v['total'],'cl':cl,**({'virtual':True} if v.get('virtual') else {})})
    fora=[x['p'] for x in out if x['p'] not in pos]
    out=[x for x in out if x['p'] in pos]  # só entram pallets que estão no mapa de carga
    out.sort(key=lambda x:(len(x['p']),x['p']))
    data={'layout':layout,'pallets':out,'extras':extra,'notas':avisos+o.nota}
    if regs:
        for r in regs:
            if r.get('palreg'): r['palreg']=True
        data['registros']=[{k2:r.get(k2) for k2 in ['reg','c','cliente','nf','tipo','qtd','unid','cond','setor','nivel','loc','obs','status','pallets','foto','palreg']} for r in regs]
    vid=(o.navio+'-vg'+o.viagem.split('/')[0]).lower().replace(' ','-')
    os.makedirs(os.path.join(o.site,'viagens'),exist_ok=True)
    arq=vid+'.json'
    unify(data)
    if regs:
        fd=os.path.join(o.site,'viagens','fotos',vid);os.makedirs(fd,exist_ok=True)
        for r in data['registros']:
            if r.get('foto'):
                b=open(os.path.join(tmpf,r['foto']),'rb').read();salt,iv=os.urandom(16),os.urandom(12)
                key=PBKDF2HMAC(algorithm=hashes.SHA256(),length=32,salt=salt,iterations=ITER).derive(o.senha.encode())
                fn=r['foto'].replace('.jpg','.bin');open(os.path.join(fd,fn),'wb').write(salt+iv+AESGCM(key).encrypt(iv,b,None));r['foto']=f'fotos/{vid}/{fn}'
    if o.manifestos:
        import sys
        sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
        import manifestos as mf
        md=os.path.join(o.site,'viagens','manifestos',vid);os.makedirs(md,exist_ok=True)
        data['manifestos']=[]
        for x in mf.ler(o.manifestos):
            u=set();c=canon(x['tomador'],u)
            if u and x['fantasia']:
                u2=set();c2=canon(x['fantasia'],u2)
                nk=re.sub(r'[^A-Z0-9]','',n(x['tomador']))
                tem=any(len(k2)>=12 and nk.startswith(k2) for k2 in (re.sub(r'[^A-Z0-9]','',n(y['c'])) for p_ in data['pallets'] for y in p_['cl']))   # tomador tem folha no próprio nome: não troca pela fantasia
                if not u2 and not tem: c=c2
            b=open(x['arquivo'],'rb').read();salt,iv=os.urandom(16),os.urandom(12)
            key=PBKDF2HMAC(algorithm=hashes.SHA256(),length=32,salt=salt,iterations=ITER).derive(o.senha.encode())
            fn=f"m{x['num']}.bin";open(os.path.join(md,fn),'wb').write(salt+iv+AESGCM(key).encrypt(iv,b,None))
            nome=re.sub(r'[^A-Za-z0-9]+','_',unicodedata.normalize('NFKD',x['tomador']).encode('ascii','ignore').decode()).strip('_')
            data['manifestos'].append({'c':c,'tomador':x['tomador'],'fantasia':x['fantasia'],'num':x['num'],'vols':x['vols'],'itens':x['itens'],'notas':x['notas'],'paginas':x['paginas'],
                                       'arquivo':f'manifestos/{vid}/{fn}','nome':f"Manifesto_{x['num']}_{nome}.pdf"})
        print(f"Manifestos: {len(data['manifestos'])}")
        unify(data)
    json.dump(encrypt(data,o.senha),open(os.path.join(o.site,'viagens',arq),'w'))
    if o.json_saida: json.dump(data,open(o.json_saida,'w'),ensure_ascii=False)
    ip=os.path.join(o.site,'viagens','viagens.json')
    idx=json.load(open(ip)) if os.path.exists(ip) else {'viagens':[]}
    idx['viagens']=[t for t in idx['viagens'] if t['id']!=vid]
    idx['viagens'].append({'id':vid,'navio':o.navio,'viagem':o.viagem,'data':o.data,'rota':o.rota,'chegada':o.chegada,'arquivo':arq})
    idx['viagens'].sort(key=lambda x:x.get('chegada',''),reverse=True)
    json.dump(idx,open(ip,'w'),ensure_ascii=False,indent=1)
    print(f'Viagem {vid}: {len(out)} pallets, {sum(c["v"] for p in out for c in p["cl"])} volumes, {len({c["c"] for p in out for c in p["cl"]})} clientes')
    print('Descartados (têm folha mas não estão no mapa):',', '.join(fora) or '—')
    print('No mapa sem folha:',', '.join(e['pallet'] for e in extra if e['pallet']) or '—')
    if regs:
        semloc=[p['p'] for p in out if p['loc']=='sem' and not p.get('virtual')]
        print(f"Registros: {len(regs)}; ligados a pallets pela NF: {sum(1 for r in regs if r['pallets'])}")
        print('Pallets sem setor definido pelas fotos:',', '.join(semloc) or '—')
    print('Nomes novos (sem agrupamento):',' | '.join(sorted(unk)) or '—')
    for x in avisos: print('AVISO',x)
if __name__=='__main__': main()
