# Mapa de carga · Além Mar Transportes

Site da equipe para localizar a carga de cada cliente no barco.

- Abre já com todos os barcos que chegam no porto na data mais recente.
- No topo dá para incluir ou tirar viagens (vários barcos juntos ou um só).
- Só entram os pallets que estão no mapa de carga.

Arquivos:
- `index.html`: a página.
- `viagens/viagens.json`: lista das viagens, com a data de chegada.
- `viagens/<navio>-vg<nº>.json`: dados de cada viagem, criptografados com a senha da equipe.

## Viagem nova

`python3 ferramentas/nova_viagem.py --navio ALRO --viagem 60/2026 --data "07/12/2026" --chegada 2026-12-07 --mapa MAPA.pdf --pallets FOLHAS1.pdf FOLHAS2.pdf --site . --senha SENHA`

Precisa de `pdftotext` (poppler) e do pacote Python `cryptography`.
