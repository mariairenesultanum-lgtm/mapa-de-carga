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
def n(s): return ''.join(c for c in unicodedata.normalize('NFD',s.upper()) if unicodedata.category(c)!='Mn')
R=[]  # lista de clientes (nome oficial + variações) carregada de clientes.json, criptografada com a senha
def canon(raw,unk):
    x=n(raw)
    for c,pats in R:
        if any(p in x for p in pats): return c
    unk.add(raw); return raw.title()
def parse_base1(page,pal):
    lines=page.splitlines()
    for i,l in enumerate(lines):
        if l.strip().startswith('BASE') and 'PALETE' in l and i+1<len(lines):
            m=re.match(r'\s*\d+\s+\d+\s+(\d\d/\d\d/\d{4})\s+(\d+)\s+(.*)',lines[i+1])
            if m: break
    else: return False
    num,prod=m.group(2),m.group(3).strip()
    cl=[]
    for l in lines:
        c=re.match(r'^(\S.*?)\s{2,}(\d+)\s+(\d\d/\d\d/\d{4})(?:\s+(.*))?$',l)
        if c and not l.startswith('CLIENTE'):
            cl.append({'cliente':c.group(1).strip(),'vols':int(c.group(2)),'docs':(c.group(4) or '').strip().rstrip(';')})
    tot=re.search(r'VOLS PALETE:\s*(\d+)',page)
    if num in pal: pal[num]['clientes']+=cl
    else: pal[num]={'produtos':prod,'clientes':cl,'total':int(tot.group(1)) if tot else None}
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
LOCS={'PORAO DA FRENTE':'frente','PORAO DO MEIO':'meio','CONVES SUPERIOR':'superior','CONVES DIREITO':'direito','CONVES ESQUERDO':'esquerdo'}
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
            pos[num]=cur
            if num not in pal: extra.append({'loc':cur,'pallet':num,'desc':re.sub(r'\s+',' ',m.group(2)).strip(' –-')})
        else: extra.append({'loc':cur,'pallet':None,'desc':re.sub(r'\s+',' ',s)})
    return pos,extra
def extra_client(desc):
    x=n(desc)
    if 'CLIENTES DIVERSOS' in x or 'CLIENTES DIVEROS' in x: return None
    for c,pats in R:
        if any(p in x for p in pats): return c
    m=re.search(r'[–-]\s*([^–-]+)$',desc)  # nome depois do último travessão
    return m.group(1).strip().title() if m and 'PALLET' not in n(m.group(1)) else None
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
    a.add_argument('--rota',default='Natal x Fernando de Noronha');a.add_argument('--mapa',required=True)
    a.add_argument('--pallets',nargs='+',required=True);a.add_argument('--site',required=True);a.add_argument('--senha',required=True)
    a.add_argument('--chegada',required=True,help='data de chegada no porto, AAAA-MM-DD (barcos com a mesma data abrem juntos)');a.add_argument('--nota',action='append',default=[]);a.add_argument('--json-saida')
    o=a.parse_args()
    global R
    R=[tuple(x) for x in decrypt(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'clientes.json'))),o.senha)]
    pal={}
    for f in o.pallets:
        t=txt(f)
        if re.search(r'N[ºo°]\s*DO PALLET:',t): parse_word(t,pal)
        else:
            for pg in t.split('\f'): parse_base1(pg,pal)
    pos,extra=parse_mapa(txt(o.mapa),pal)
    for e in extra: e['cliente']=extra_client(e['desc'])
    unk=set();out=[];avisos=[]
    for k,v in pal.items():
        cl=[]
        for c in v['clientes']:
            raw=re.sub(r'\s{2,}',' ',re.sub(r'\s+EXCLUSIVO:.*','',c['cliente']))
            cl.append({'c':canon(raw,unk),'raw':raw,'v':c['vols'],'doc':c['docs']})
        s=sum(c['v'] for c in cl)
        if v['total'] is not None and s!=v['total'] and k in pos: avisos.append(f'Pallet {k}: soma dos clientes ({s}) diferente do total da folha ({v["total"]}).')
        out.append({'p':k,'prod':v['produtos'].replace(',',', ').title(),'loc':pos.get(k,'sem'),'tot':v['total'],'cl':cl})
    fora=[x['p'] for x in out if x['loc']=='sem']
    out=[x for x in out if x['loc']!='sem']  # só entram pallets que estão no mapa de carga
    out.sort(key=lambda x:(len(x['p']),x['p']))
    data={'pallets':out,'extras':extra,'notas':avisos+o.nota}
    vid=(o.navio+'-vg'+o.viagem.split('/')[0]).lower().replace(' ','-')
    os.makedirs(os.path.join(o.site,'viagens'),exist_ok=True)
    arq=vid+'.json'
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
    print('Nomes novos (sem agrupamento):',' | '.join(sorted(unk)) or '—')
    for x in avisos: print('AVISO',x)
if __name__=='__main__': main()
