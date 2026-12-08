#!/usr/bin/env python3
"""Acrescenta manifestos a uma viagem já publicada (sem refazer a viagem).
Uso: python3 add_manifestos.py --viagem alro-vg60 --manifestos PASTA --site .. --senha SENHA
Manifesto com número que já existe é substituído."""
import argparse,json,os,re,sys,unicodedata
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import nova_viagem as nv, manifestos as mf
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def main():
    a=argparse.ArgumentParser()
    a.add_argument('--viagem',required=True);a.add_argument('--manifestos',required=True)
    a.add_argument('--site',required=True);a.add_argument('--senha',required=True)
    o=a.parse_args();vid=o.viagem
    nv.R[:]=[tuple(x) for x in nv.decrypt(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'clientes.json'))),o.senha)]
    tp=os.path.join(o.site,'viagens',vid+'.json');data=nv.decrypt(json.load(open(tp)),o.senha)
    md=os.path.join(o.site,'viagens','manifestos',vid);os.makedirs(md,exist_ok=True)
    data.setdefault('manifestos',[])
    for x in mf.ler(o.manifestos):
        u=set();c=nv.canon(x['tomador'],u)
        if u and x['fantasia']:
            u2=set();c2=nv.canon(x['fantasia'],u2)
            if not u2: c=c2
        b=open(x['arquivo'],'rb').read();salt,iv=os.urandom(16),os.urandom(12)
        fn=f"m{x['num']}.bin";open(os.path.join(md,fn),'wb').write(salt+iv+AESGCM(nv._key(o.senha,salt,nv.ITER)).encrypt(iv,b,None))
        nome=re.sub(r'[^A-Za-z0-9]+','_',unicodedata.normalize('NFKD',x['tomador']).encode('ascii','ignore').decode()).strip('_')
        data['manifestos']=[m for m in data['manifestos'] if str(m['num'])!=str(x['num'])]
        data['manifestos'].append({'c':c,'tomador':x['tomador'],'fantasia':x['fantasia'],'num':x['num'],'vols':x['vols'],'itens':x['itens'],'notas':x['notas'],'paginas':x['paginas'],
                                   'arquivo':f'manifestos/{vid}/{fn}','nome':f"Manifesto_{x['num']}_{nome}.pdf"})
        print(f"+ manifesto {x['num']}: {c} ({x['vols']} vols){'  [cliente novo: conferir nome]' if u and c!=nv.canon(x['fantasia'] or '',set()) else ''}")
    nv.unify(data)
    json.dump(nv.encrypt(data,o.senha),open(tp,'w'))
    print('Total de manifestos na viagem:',len(data['manifestos']))

if __name__=='__main__': main()
