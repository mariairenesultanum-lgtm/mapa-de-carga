# Mapa de carga · Além Mar Transportes

Site da equipe para localizar a carga de cada cliente no barco.

- Abre já com todos os barcos que chegam no porto na data mais recente; no topo dá para incluir ou tirar viagens.
- Só entram os pallets que estão no mapa de carga (mais a carga solta, nos mapas com conferência fotográfica).
- Fotos da conferência ficam na tela de cada cliente.
- Tudo protegido pela senha da equipe: dados, fotos e lista de clientes são criptografados.

## Viagem nova

Mapa por posição (ALRO):
`python3 ferramentas/nova_viagem.py --navio ALRO --viagem 60/2026 --data "07/12/2026" --chegada 2026-12-08 --mapa MAPA.pdf --pallets FOLHAS.pdf --site . --senha SENHA`

Mapa com registro fotográfico (Ambipar):
`python3 ferramentas/nova_viagem.py --navio "AMBIPAR 440" --viagem 36/2026 --data "05/12/2026" --chegada 2026-12-06 --rota "Recife x Fernando de Noronha" --conferencia MAPA.pdf --pallets FOLHAS.pdf --site . --senha SENHA`

Precisa de `pdftotext`/`pdfimages` (poppler), Pillow e `cryptography`.
