#!/usr/bin/env python3
"""Lista de ATO DA ENTREGA (clientes que só recebem a carga depois de pagar) de uma viagem.
Uso: python3 ato_entrega.py --viagem alro-vg60 --lista LISTA.txt --site .. --senha SENHA
A lista pode ser o PDF "CLIENTES A SEREM PAGOS NO ATO DA ENTREGA" (liga pelo nº do manifesto)
ou um texto/CSV com um cliente por linha; depois de ';' (opcional) vem a observação.
  Pousada do Mirante; pagar antes de liberar
  JOAO DA SILVA
Pode rodar de novo quantas vezes quiser: a lista nova substitui a anterior.
Para tirar a lista da viagem: --remover."""
import argparse,datetime,json,os,re,sys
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

def ler_lista(path):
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
    a.add_argument('--site',required=True);a.add_argument('--senha',required=True);a.add_argument('--remover',action='store_true')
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
    json.dump(nv.encrypt(data,o.senha),open(dest,'w'))
    print(f'{len(itens)} clientes no ato da entrega de {o.viagem}; {len(itens)-len(fora)} encontrados na viagem.')
    for f in fora: print('  NÃO ENCONTRADO na viagem (conferir o nome):',f)

if __name__=='__main__': main()
