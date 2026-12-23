# Mapa de carga · Além Mar Transportes

Site da equipe para localizar a carga de cada cliente no barco.

- Abre na viagem atual mais recente. No topo ficam as **Viagens atuais**, em destaque; as outras ficam recolhidas em **Viagens antigas**.
- Uma viagem vira antiga sozinha 2 dias depois que o barco desatraca de Noronha, pelo Radar Noronha (`/radar-noronha/viagens.json`); é o tempo da entrega. Se o Radar não tiver a hora da desatracação, vira antiga na data da viagem seguinte do mesmo barco. Para forçar, pôr `"situacao":"antiga"` ou `"situacao":"atual"` na viagem em `viagens/viagens.json`.
- Só entram os pallets que estão no mapa de carga (mais a carga solta, nos mapas com conferência fotográfica).
- Fotos da conferência e manifestos (ver e baixar) ficam na tela de cada cliente.
- Ambipar 440: planta do convés principal (10 posições + castelo de proa, conforme o desenho da conferência). No site aparece só o local destacado e o nome da posição (lado esquerdo/direito · junto ao casario, meio-ré, meio, meio-vante, junto ao castelo), sem número de área, para não confundir com número ou quantidade de pallet. Fotos de pallet (registro com o nº do pallet no lugar da NF) valem para todos os clientes do pallet.
- Ambipar, relatório novo (páginas NÍVEL 1/2/3): a posição de cada pallet sai do quadrado em que ele está no tabuleiro de 20 x 8 (a coluna Setor dessas páginas vem sempre "Convés 1" e é ignorada). Sem as folhas (`--pallets`), os pallets entram só com o local.
- Pallets citados pelo número na anotação do registro (ex.: Porão 3) ou no tabuleiro do convés ganham o local. Se a relação de pallets vier cortada, completa pelas folhas. `--incluir-fora`: folha sem lugar no mapa entra como local a confirmar. `--extras-json`: cargas sem número anotadas na conferência.
- ALRO: planta com Convés principal (convés superior, tejupá, convés esquerdo/direito, popa) e Porões (refrigerada, porão da frente, porão do meio, porão da popa).
- Porto Vale XXI: planta com Convés, Proa e Castelo de proa, e Porões 1 a 5 (nomes da conferência). Usar `--navio "PORTO VALE XXI"` com `--conferencia`.
- Pallet repetido no mapa do ALRO: a folha fica na primeira área e a outra aparece como repetida, com aviso em Pendências.
- Tudo protegido pela senha da equipe: dados, fotos e lista de clientes são criptografados.

## Viagem nova

Mapa por posição (ALRO):
`python3 ferramentas/nova_viagem.py --navio ALRO --viagem 60/2026 --data "07/12/2026" --chegada 2026-12-08 --mapa MAPA.pdf --pallets FOLHAS.pdf --site . --senha SENHA`

Folhas escaneadas: transcrever para JSON e usar `--pallets-json FOLHAS.json`; mapa com ajustes: `--mapa-txt MAPA.txt`; manifestos: `--manifestos PASTA`.

Mapa com registro fotográfico (Ambipar):
`python3 ferramentas/nova_viagem.py --navio "AMBIPAR 440" --viagem 36/2026 --data "05/12/2026" --chegada 2026-12-06 --rota "Recife x Fernando de Noronha" --conferencia MAPA.pdf --pallets FOLHAS.pdf --site . --senha SENHA`

Precisa de `pdftotext`/`pdfimages` (poppler), Pillow e `cryptography`.

## Ato da entrega

Clientes que só recebem depois de pagar. Lista em texto (um cliente por linha; observação opcional depois de `;`):
`python3 ferramentas/ato_entrega.py --viagem alro-vg60 --lista ATO.txt --site . --senha SENHA`
Com o extrato de títulos em aberto (PDF do sistema, uma página por cliente): acrescentar `--extrato EXTRATO.pdf`; cada página fica no cliente para ver e baixar, e a 1ª página (a lista em imagem) fica em Pendências. Lista em imagem: transcrever para JSON e usar `--lista LISTA.json`. Rodar de novo substitui a lista; `--remover` tira. Aparece em vermelho no cliente, nos pallets, no texto do WhatsApp e em Pendências.
