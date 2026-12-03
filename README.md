# precos-farmacias

DESID/SE/MS · iniciado em 02/12/2026. Preço de medicamentos por EAN em três fontes: tabela da **CMED**, **farmácias online**
(9 redes) e **compras públicas** (Banco de Preços em Saúde / Compras.gov.br). O projeto começou pela **semaglutida**
(Ozempic, Wegovy, Rybelsus e demais marcas); cada novo fármaco entra em subpastas próprias.
Metodologia replicada de `../PFPB-orcamento-pessoal` (coleta nas redes, protocolo do agente) e `../farmanguinhos-planta`
(BPS/CATMAT, relatório e apresentação).

## Estrutura
```
database/
  raw/_comum/            fontes compartilhadas (alíquotas de ICMS por UF)
  raw/<substancia>/      o que veio da fonte, sem mexer: redes/{vtex,agente}, bps, curadoria
  processed/<substancia>/  gerado pelos scripts (refazível a partir do raw)
  metadata/              README_BANCOS.md (bancos, relações, granularidade) e dicionarios/ (1 CSV por tabela)
scripts/
  _paths.py              caminhos e cadastro das redes (variável SUBSTANCIA, padrão semaglutida)
  gera_dicionarios.py    regera os dicionários de dados a partir das tabelas
  <substancia>/          01–05 (coleta, CMED, BPS), 06 (estatísticas); COLETA_NAVEGADOR.md é o roteiro de coleta
outputs/
  apresentacao/<substancia>/   estatisticas/<substancia>/   relatorios/<substancia>/
docs-markdown/
  <substancia>/          ACHADOS.md, DIVERGENCIAS.md, PENDENCIAS.md
```
Leia primeiro `database/metadata/README_BANCOS.md`. A lista oficial CMED (12 MB) não é copiada: `scripts/_paths.py` procura em
`../PFPB-orcamento-pessoal/...` e, se não achar, use `CMED_XLSX=/caminho/arquivo.xlsx`.

## Rodar (semaglutida)
```
cd scripts/semaglutida
python3 01_eans_semaglutida.py     # CMED -> database/processed/semaglutida/eans_semaglutida.csv (48 EAN) + termos_busca.csv
python3 02_pacotes_chrome.py       # gera o JS (VTEX) e os protocolos .md (agente) em database/raw/semaglutida/redes/
#   ... coleta no Chrome: ver COLETA_NAVEGADOR.md ...
python3 03_ingere_coleta.py        # logs -> precos_redes_semaglutida.csv (+ alertas, EAN fora da CMED)
python3 04_cmed_investigacao.py    # EAN x CMED: PF/PMC por alíquota, preço por mg, índice vs referência
python3 05_bps_investigacao.py     # compras públicas x CMED: preço por caneta/comprimido vs PF da UF
python3 -W ignore 06_estatisticas.py   # distribuição entre redes e comparação com o governo -> outputs/estatisticas/semaglutida/
cd .. && python3 gera_dicionarios.py
```
Para outro fármaco: `SUBSTANCIA=<nome> python3 scripts/<nome>/01_....py` (ver seção 7 de `README_BANCOS.md`).
Requer `pandas` e `openpyxl`.

## Entregas (semaglutida)
- Relatório: `outputs/relatorios/semaglutida/Relatorio_precos_semaglutida.docx`
- Apresentação: `outputs/apresentacao/semaglutida/Apresentacao_precos_semaglutida.pptx`
- Estatísticas (4 tabelas e 4 figuras): `outputs/estatisticas/semaglutida/`
- Achados, divergências e pendências: `docs-markdown/semaglutida/`

## Dados
Só preço de mercado (vitrine das redes, sem login), a lista pública da CMED e compras públicas. Dados individuais (CPF)
nunca entram neste repositório.
