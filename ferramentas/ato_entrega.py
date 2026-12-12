#!/usr/bin/env python3
"""Lista de ATO DA ENTREGA (clientes que só recebem a carga depois de pagar) de uma viagem.
Uso: python3 ato_entrega.py --viagem alro-vg60 --lista LISTA.txt --site .. --senha SENHA
A lista pode ser o PDF "CLIENTES A SEREM PAGOS NO ATO DA ENTREGA" (liga pelo nº do manifesto)
ou um texto/CSV com um cliente por linha; depois de ';' (opcional) vem a observação.
  Pousada do Mirante; pagar antes de liberar
  JOAO DA SILVA
Pode rodar de novo quantas vezes quiser: a lista nova substitui a anterior.
Para tirar a lista da viagem: --remover.
--extrato PDF: "RELAÇÃO DE TÍTULOS EM ABERTO" (uma página por cliente). Cada página é ligada ao cliente da
lista pelo nome (Razão/Fantasia) e fica no site para ver e baixar, criptografada. Se a 1ª página do PDF
for a própria lista (imagem), ela também fica disponível em Pendências.
--lista-json: lista já transcrita, [{"raw","man","valor","contato","obs"}] (quando a lista do PDF é imagem)."""
import argparse,datetime,io,json,os,re,subprocess,sys,unicodedata
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import nova_viagem as nv

def key(s): return re.sub(r'[^A-Z0-9]','',nv.n(s))

def ler_pdf(path):
    """PDF "CLIENTES A SEREM PAGOS NO ATO DA ENTREGA": cliente, manifesto, valor, telefone e contato."""
    out=[]
    for l in nv.txt(path).splitlines():
        m=re.match(r'^\s*(.+?)\s{2,}(\d{4,7})\s+(R\$\s*[\d.,]+)\s*(.*)$',l)
        if m: out.append({'raw':m.group(1).strip(),'obs':'','man':m.group(2),'valor':m.group(3).replace('  ',' '),'contato':re.sub(r'\s+',' ',m.group(4)).strip()})
    return out

def ler_extrato(path):
    """Páginas do extrato de títulos em aberto: razão, fantasia, nº de títulos e total corrigido."""
    from pypdf import PdfReader
    rd=PdfReader(path);out=[];capa=None
    for i,pg in enumerate(rd.pages):
        t=subprocess.run(['pdftotext','-layout','-f',str(i+1),'-l',str(i+1),path,'-'],capture_output=True,text=True).stdout
        if 'TITULOS EM ABERTO' not in nv.n(t):
            if i==0: capa=i
            continue
        razao=re.search(r'Raz[ãa]o:[ \t]*(.+)',t).group(1).strip();fant=(re.search(r'Fantasia:[ \t]*(.*)',t) or [None,''])[1].strip()
        tot=re.search(r'Totais\s+([\d.,]+)\s+([\d.,]+)\s+([\d.,]+)\s+([\d.,]+)',t)
        nt=re.search(r'Titulos Impressos:\s*(\d+)',t)
        out.append({'pag':i,'razao':razao,'fantasia':fant,'total':'R$ '+tot.group(4) if tot else '','original':'R$ '+tot.group(1) if tot else '','titulos':int(nt.group(1)) if nt else None,
                    'data':(re.search(r'Impresso em:\s*\S+,?\s*(.*)',t) or [None,''])[1].strip()})
    return rd,out,capa

def salva_pdf(rd,pags,dest,senha):
    from pypdf import PdfWriter
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    w=PdfWriter()
    for i in pags: w.add_page(rd.pages[i])
    bio=io.BytesIO();w.write(bio);b=bio.getvalue()
    salt,iv=os.urandom(16),os.urandom(12)
    open(dest,'wb').write(salt+iv+AESGCM(nv._key(senha,salt,nv.ITER)).encrypt(iv,b,None))

def slug(s): return re.sub(r'[^A-Za-z0-9]+','_',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode()).strip('_')

def ler_lista(path):
    if path.lower().endswith('.json'): return [{'obs':'',**x} for x in json.load(open(path,encoding='utf-8'))]
    if path.lower().endswith('.pdf'): return ler_pdf(path)
    out=[]
    for l in open(path,encoding='utf-8-sig'):
        l=l.strip()
        if not l or l.startswith('#'): continue
        nome,_,obs=l.partition(';')
        nome=nome.strip().strip('"');obs=obs.strip().strip('"')
        if nv.n(nome) in ('CLIENTE','NOME','CLIENTES'): continue
        out.append({'raw':nome,'obs':obs})
    return out

def main():
    a=argparse.ArgumentParser()
    a.add_argument('--viagem',required=True,help='id da viagem, ex.: alro-vg60');a.add_argument('--lista')
    a.add_argument('--site',required=True);a.add_argument('--senha',required=True);a.add_argument('--remover',action='store_true');a.add_argument('--extrato')
    o=a.parse_args()
    dest=os.path.join(o.site,'viagens','ato',o.viagem+'.json')
    if o.remover:
        if os.path.exists(dest): os.remove(dest)
        print('Lista de ato da entrega removida de',o.viagem);return
    nv.R[:]=[tuple(x) for x in nv.decrypt(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'clientes.json'))),o.senha)]
    trip=nv.decrypt(json.load(open(os.path.join(o.site,'viagens',o.viagem+'.json'))),o.senha)
    nomes=set()
    for p in trip['pallets']: nomes|={c['c'] for c in p['cl']}
    for e in trip['extras']:
        if e.get('cliente'): nomes.add(e['cliente'])
        nomes|=set(e.get('clientes') or [])
    nomes|={x['c'] for x in trip.get('registros',[])+trip.get('manifestos',[])}
    kn={key(x):x for x in nomes}
    itens=[];fora=[]
    mans={str(m.get('num')):m['c'] for m in trip.get('manifestos',[])}
    for it in ler_lista(o.lista):
        raw=it['raw'];c=nv.canon(raw,set());k=key(c);kr=key(raw)
        hit=mans.get(it.get('man') or '') or kn.get(k) or kn.get(kr)
        if not hit:
            cand=[x for kx,x in kn.items() if len(kr)>=10 and (kx.startswith(kr) or kr.startswith(kx))]
            if len(cand)==1: hit=cand[0]
        itens.append({**it,'cliente':hit or c,'achado':bool(hit)})
        if not hit: fora.append(raw)
    os.makedirs(os.path.dirname(dest),exist_ok=True)
    data={'atualizado':datetime.datetime.now().strftime('%d/%m/%Y %H:%M'),'itens':itens}
    if o.extrato:
        rd,ex,capa=ler_extrato(o.extrato)
        ed=os.path.join(o.site,'viagens','ato','extratos',o.viagem)
        if os.path.isdir(ed):
            for f in os.listdir(ed): os.remove(os.path.join(ed,f))
        os.makedirs(ed,exist_ok=True)
        base=lambda s:key(re.split(r'\s[–-]\s',s)[0])
        usados=set()
        for it in itens:
            kr=base(it['raw'])
            cand=[e for e in ex if any(key(e[f]) and (key(e[f]).startswith(kr) or kr.startswith(key(e[f]))) for f in ('razao','fantasia'))]
            if not cand:  # nome da lista diferente do extrato: tenta pelo nome do cliente na viagem
                kc=key(it['cliente']);cand=[e for e in ex if kc and any(key(e[f]) and (key(e[f]).startswith(kc) or kc.startswith(key(e[f]))) for f in ('razao','fantasia'))]
            if len(cand)!=1: print('  Extrato não encontrado para',it['raw'],f'({len(cand)} candidatos)');continue
            e=cand[0];usados.add(e['pag'])
            fn=f"e{it.get('man') or slug(it['raw'])}.bin"
            salva_pdf(rd,[e['pag']],os.path.join(ed,fn),o.senha)
            it['extrato']={'arquivo':f'ato/extratos/{o.viagem}/{fn}','nome':f"Extrato_titulos_{slug(e['razao'])}.pdf",'razao':e['razao'],'fantasia':e['fantasia'],
                           'total':e['total'],'original':e['original'],'titulos':e['titulos'],'data':e['data'],'iter':nv.ITER}
        for e in ex:
            if e['pag'] not in usados: print('  Página de extrato sem cliente na lista:',e['razao'])
        if capa is not None:
            salva_pdf(rd,[capa],os.path.join(ed,'lista.bin'),o.senha)
            data['lista']={'arquivo':f'ato/extratos/{o.viagem}/lista.bin','nome':f'Lista_ato_da_entrega_{o.viagem}.pdf','iter':nv.ITER}
        print(f'{sum(1 for i in itens if i.get("extrato"))} extratos ligados aos clientes.')
    json.dump(nv.encrypt(data,o.senha),open(dest,'w'))
    print(f'{len(itens)} clientes no ato da entrega de {o.viagem}; {len(itens)-len(fora)} encontrados na viagem.')
    for f in fora: print('  NÃO ENCONTRADO na viagem (conferir o nome):',f)

if __name__=='__main__': main()
