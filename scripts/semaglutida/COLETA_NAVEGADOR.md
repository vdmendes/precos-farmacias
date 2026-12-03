# Coleta de preços de semaglutida no Chrome — passo a passo

Três coletas, todas no **Chrome em janela anônima** (sem login, sem CEP, sem CPF). Os arquivos de coleta já estão gerados
(`python3 scripts/02_pacotes_chrome.py` os refaz). A lista tem **48 EAN** (CMED 09/09/2026: Ozempic, Wegovy, Rybelsus,
Poviztra, Extensior, Ozivy, Semaclique, Orsema, Owozy, Seemasun, Zempneo, Semavy).

## Parte 1 — 5 redes com API pública (VTEX): console do Chrome, ~3 min por rede
Pague Menos · Extrafarma · Drogaria São Paulo · Drogarias Pacheco · Farmácias São João

1. Abra o site da rede numa **janela anônima** (ex.: `https://www.paguemenos.com.br`). O script não envia cookies
   (`credentials: 'omit'`), então uma aba normal dá o mesmo preço anônimo.
2. `F12` → aba **Console**. Se o Chrome avisar sobre colar, digite `allow pasting` + Enter.
3. Abra `database/raw/semaglutida/redes/vtex/coleta_vtex_navegador.js`, copie **tudo**, cole no console, Enter. Não feche a aba.
4. O script faz (a) a busca por cada um dos 48 EAN e (b) a busca por 13 termos (semaglutida + marcas) para achar
   **EAN que não estão na CMED**. Pausa de 1,2 s entre chamadas; no primeiro captcha/403/429 ele para e baixa o parcial.
5. Ao final baixa `coleta_log_<REDE>.csv`. Salve em **`database/raw/semaglutida/redes/vtex/`** (o nome já vem certo; não renomeie).
   Se o download for bloqueado: no console, `copy(window.__sema_csv)` e cole num arquivo.
6. Repita nas outras 4 redes (o script reconhece a rede pelo endereço da aba).

## Parte 2 — 4 redes sem API: agente do Claude no Chrome (aba anônima)
Droga Raia · Drogasil · Panvel · Drogaria Araujo — uma rede por conversa.

1. Abra o site da rede em aba anônima e o Claude no Chrome nessa aba.
2. Anexe os 4 arquivos de `database/raw/semaglutida/redes/agente/<REDE>/`: `PROTOCOLO_<REDE>.md`, `coleta_precos_<REDE>.csv`,
   `rede_<REDE>.csv`, `coleta_log_<REDE>.csv`. Peça: *"siga o PROTOCOLO anexo"*.
3. O agente consulta os 48 EAN, entrega o log a cada 20 e depois faz a descoberta pelos termos.
4. Salve o log final **por cima** de `database/raw/semaglutida/redes/agente/<REDE>/coleta_log_<REDE>.csv`.
5. Raia e Drogasil (grupo RD) bloquearam a coleta em set/2026 (Akamai): se bloquear, o agente para; guarde o parcial.

## Parte 3 — compras públicas (Banco de Preços em Saúde / Compras.gov.br)
1. Abra `https://dadosabertos.compras.gov.br` (qualquer janela; é API aberta).
2. Console → cole `scripts/coleta_bps_navegador.js` → Enter. Ele procura os CATMAT de semaglutida no catálogo
   (e já inclui 611249, 462141, 611245 e 611246) e baixa **2 arquivos**.
3. Salve `bps_precos_semaglutida.tsv` e `bps_catmat_semaglutida.csv` em **`database/raw/semaglutida/bps/`**.
O BPS/SIASG **não traz EAN**: o vínculo com os EAN é por CATMAT + concentração + volume + marca.

## Depois
Avise quando os arquivos estiverem em `raw/`. Então rodo `03_ingere_coleta.py` (consolida e confere contra o PMC),
o cruzamento com o BPS e gero o relatório e a apresentação.
