# -*- coding: utf-8 -*-
"""02 - Mecanismo de busca: gera os pacotes de coleta para rodar no Chrome.

Entrada  database/processed/semaglutida/eans_semaglutida.csv, database/processed/semaglutida/termos_busca.csv   (do 01)
Saida    database/raw/semaglutida/redes/vtex/coleta_vtex_navegador.js        console do Chrome, 5 redes VTEX (Pague Menos, Extrafarma,
                                                        Drogaria Sao Paulo, Pacheco, Sao Joao): busca por EAN + por termo
         database/raw/semaglutida/redes/agente/<REDE>/                       4 redes sem API (Raia, Drogasil, Panvel, Araujo): agente do Claude
                                                        no Chrome, aba anonima
             PROTOCOLO_<REDE>.md  coleta_precos_<REDE>.csv  rede_<REDE>.csv  coleta_log_<REDE>.csv
Ciclo    ver scripts/COLETA_NAVEGADOR.md. Rodar de novo atualiza as planilhas; o log (se ja tem linhas) NAO e sobrescrito.
"""
import json, os
import pandas as pd
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))  # _paths.py fica em scripts/
from _paths import RAW, P, REDES

d = pd.read_csv(P('eans_semaglutida.csv'), dtype=str, encoding='utf-8-sig').fillna('')
termos = pd.read_csv(P('termos_busca.csv'), dtype=str, encoding='utf-8-sig').TERMO.tolist()
AQUI = os.path.dirname(os.path.abspath(__file__))

# ---- 1) JS para redes VTEX ------------------------------------------------------------------------------
vt = {k: v for k, v in REDES.items() if v[2] == 'vtex'}
hosts = {}
for rid, (nome, url, _) in vt.items():
    h = url.split('//')[1]
    hosts[h] = rid; hosts[h.replace('www.', '')] = rid
dados = {'eans': d[['EAN', 'PRODUTO', 'APRESENTACAO', 'PMC_MAX_REF']].to_dict('records'), 'termos': termos}
js = open(os.path.join(AQUI, 'coleta_vtex_navegador.template.js'), encoding='utf-8').read()
js = js.replace('/*__DADOS__*/ null', json.dumps(dados, ensure_ascii=False)).replace('/*__HOSTS__*/ null', json.dumps(hosts))
os.makedirs(os.path.join(RAW, 'redes', 'vtex'), exist_ok=True)
open(os.path.join(RAW, 'redes', 'vtex', 'coleta_vtex_navegador.js'), 'w', encoding='utf-8').write(js)
print(f'database/raw/semaglutida/redes/vtex/coleta_vtex_navegador.js | {len(d)} EAN + {len(termos)} termos | redes: {", ".join(vt)}')

# ---- 2) pacotes para o agente (redes sem API) ----------------------------------------------------------
LOGC = ['EAN', 'REDE_ID', 'STATUS', 'PRECO', 'PRECO_DE', 'URL', 'DATA', 'EAN_CONFIRMADO', 'PRODUTO_SITE', 'OBS']
OBS_REDE = {
    'RAIA': 'Itens de "Loja parceira" (marketplace): registre o preço normalmente e escreva `loja parceira` em OBS. '
            'No PFPB (set/2026) o grupo RD bloqueou a coleta (Akamai): ao primeiro bloqueio, pare e entregue o log.',
    'DROGASIL': 'Mesmo grupo da Raia (preços podem coincidir). Itens de "Loja parceira": escreva `loja parceira` em OBS. '
                'Ao primeiro bloqueio (Akamai), pare e entregue o log.',
    'PANVEL': 'O site escolhe a loja pela região. Não informe CEP; se aparecer a loja/cidade escolhida pelo site, anote em OBS. '
              'O EAN aparece na ficha técnica como "Código de Barras".',
    'ARAUJO': '',
}
MD = """# Coleta de preços de SEMAGLUTIDA — @@NOME@@ (@@RID@@)

Você é um agente coletando preços de medicamentos no site **@@SITE@@**, nesta aba anônima.
Os arquivos anexados são:

- `coleta_precos_@@RID@@.csv`: a lista de apresentações de semaglutida (1 linha por EAN, 48 no total).
- `rede_@@RID@@.csv`: os dados da rede.
- `coleta_log_@@RID@@.csv`: o log, onde você registra cada consulta.

**Objetivo:** o preço de venda ao público que um **visitante anônimo** vê no site, sem
login, sem CEP, sem CPF e sem convênio.

## Antes de começar
- Use **só esta aba**, dentro da janela anônima, e apenas o site @@SITE@@.
- **Não informe CEP nem localização.** Se o site pedir, feche o aviso sem preencher.
  Se o navegador pedir permissão de localização, **bloqueie**.
- Não faça login, não informe CPF nem e-mail, e não ative convênio, fidelidade ou PBM.
- Semaglutida é de **tarja vermelha com retenção de receita**: o site pode exibir o preço e pedir receita só no
  carrinho. **Não finalize compra nem envie receita.** Registre o preço de vitrine.

## Parte 1 — por EAN
Consulte as linhas de `coleta_precos_@@RID@@.csv` com `STATUS_@@RID@@` **vazio**, em ordem crescente de
`PRIORIDADE`. Pule as que já têm status.

Faça **todas** as linhas pendentes nesta conversa, sem esperar resposta entre elas. A cada 20 EANs,
**entregue o arquivo `coleta_log_@@RID@@.csv` completo para download** (todas as linhas que já estavam
nele mais as novas) e **continue em seguida**: é só um ponto de salvamento. Ao terminar, entregue o log final.
Nunca apague linhas antigas. Se a conversa ficar longa demais, entregue o log e avise em que PRIORIDADE parou.

Faça uma busca por vez e espere 3 a 5 segundos entre buscas. Se aparecer **captcha ou bloqueio**, pare:
registre `STATUS=bloqueado` no EAN da vez e entregue o log.

### Procedimento para cada EAN
1. Busque o **EAN** (13 dígitos) na caixa de busca do site.
2. **Confirme que é o mesmo produto.**
   - Se a página mostra o **mesmo EAN**, use `EAN_CONFIRMADO=sim`.
   - Se a página mostra **outro EAN**, mas o produto, o laboratório e a apresentação (concentração, volume por
     caneta e canetas por caixa; ou mg e comprimidos por caixa) são os mesmos, use `EAN_CONFIRMADO=nao` e
     escreva em `OBS`: `site mostra EAN <13 dígitos>`.
   - Se o site não mostra EAN, confira `PRODUTO`, `LABORATORIO` e `APRESENTACAO`. Se baterem,
     use `EAN_CONFIRMADO=nao` e explique em `OBS`.
3. **Se a busca pelo EAN não achar nada**, tente uma vez pelo nome do `PRODUTO` mais a concentração.
   Aceite apenas o **mesmo laboratório e a mesma apresentação**. **Não substitua** por outra marca, outra
   concentração (0,68 / 1,34 / 2,27 / 3,2 mg/mL) nem outro volume (1,5 mL × 3 mL). Se o site mostrar só produtos
   sugeridos ou parecidos, o status é `nao_encontrado`.
   Se o produto achado tiver **outro EAN que também está na lista**, registre `nao_encontrado` para o EAN buscado e
   anote em `OBS` `corresponde ao EAN <13 dígitos> da lista` (o preço fica só na linha daquele EAN).
4. **Preço** de **1 caixa** (1 caneta ou a caixa de comprimidos, conforme `APRESENTACAO`), à vista:
   - `PRECO` = preço principal ("por"). `PRECO_DE` = preço riscado ("de"), se houver.
   - **Ignore** Pix, cupom, "leve 2/3", app, assinatura/recompra e desconto via CPF ou laboratório.
     Anote em `OBS` o que foi ignorado.
5. **Acrescente uma linha** ao log.

## Parte 2 — descoberta (depois de terminar os EANs)
Busque, um por vez, os termos: **@@TERMOS@@**. Para cada termo, percorra só a **primeira página** de resultados.
Para cada produto de semaglutida que aparecer **com um EAN que NÃO está** em `coleta_precos_@@RID@@.csv`
(inclui manipulados, importados e marcas novas), acrescente uma linha ao log com `STATUS=ok` (ou `indisponivel`),
o EAN do site em `EAN`, `EAN_CONFIRMADO=sim` e, em `OBS`, o texto `FORA DA LISTA CMED; termo=<termo>`.
Se o site não exibir EAN, use `EAN` vazio e escreva em `OBS` `sem EAN no site; FORA DA LISTA CMED`.
Não repita produtos já registrados na Parte 1.
**Para cada termo pesquisado, acrescente sempre uma linha ao log**, mesmo quando não achar nada novo:
`EAN` vazio, `STATUS=nao_encontrado` e `OBS=DESCOBERTA termo=<termo>: nenhum EAN novo`. É o registro de que a busca foi feita.

### STATUS
| STATUS | Quando usar |
|---|---|
| `ok` | Encontrado, com preço |
| `nao_encontrado` | Não achou nem pelo EAN nem pelo nome com a mesma apresentação |
| `indisponivel` | Existe, mas está esgotado ou indisponível (registre o preço se ele aparecer) |
| `exige_cep` | O preço só aparece com CEP ou loja informados |
| `bloqueado` | Captcha, erro de acesso ou site fora do ar |
| `duvida` | Preço ambíguo (só Pix ou app, faixa de preço, caixa diferente); explique em `OBS` |

### Formato do log (CSV, separador vírgula)
```
@@LOGC@@
@@EX1@@
@@EX2@@
```
- `REDE_ID` é sempre `@@RID@@`.
- `PRECO` e `PRECO_DE` levam ponto decimal e não levam "R$".
- `DATA` é a hora da consulta, no formato `AAAA-MM-DD HH:MM`.
- `URL` é o link da página do produto. `PRODUTO_SITE` é o nome exato que aparece no site.
- Campo com vírgula vai entre aspas.

## Checagem rápida antes de registrar
`PMC_MAX_REF` é o teto legal do preço por embalagem (CMED, ICMS 18%).
- **Preço até 6% acima do teto:** é o PMC de uma UF com ICMS maior que 18%; registre como `ok` e anote em `OBS`.
- **Preço mais de 6% acima do teto:** confira de novo (caixa de outro tamanho?). Se persistir, `STATUS=duvida`.
- **Marcas novas** (Ozivy, Semaclique, Owozy, Semavy, Orsema, Seemasun, Zempneo) e as segundas marcas do Novo Nordisk
  (Poviztra, Extensior) vendem de fato a **40% a 80% do teto**. Se a página é da mesma caixa, registre `ok` e anote em `OBS`.
- **Preço abaixo de 35% do teto:** provavelmente é outro produto ou outra caixa; confira. Se persistir, `STATUS=duvida`.

São medicamentos de alto custo: preços de centenas a milhares de reais são normais.
@@OBS_REDE@@"""

ag = {k: v for k, v in REDES.items() if v[2] == 'agente'}
for rid, (nome, site, _) in ag.items():
    pdir = os.path.join(RAW, 'redes', 'agente', rid); os.makedirs(pdir, exist_ok=True)
    t = d[['PRIORIDADE', 'EAN', 'PRODUTO', 'APRESENTACAO', 'LABORATORIO', 'TIPO_DE_PRODUTO', 'VIA', 'MG_TOTAL_CAIXA', 'PMC_MAX_REF']].copy()
    for c in ['PRECO', 'PRECO_DE', 'STATUS', 'URL', 'DATA']:
        t[f'{c}_{rid}'] = ''
    lg = os.path.join(pdir, f'coleta_log_{rid}.csv')
    if os.path.exists(lg) and sum(1 for _ in open(lg, encoding='utf-8-sig')) > 1:       # preenche com o que o log ja tem
        L = pd.read_csv(lg, dtype=str, encoding='utf-8-sig').fillna('')
        L = L[L.STATUS.isin(['ok', 'indisponivel', 'nao_encontrado', 'duvida', 'exige_cep'])].drop_duplicates('EAN', keep='last').set_index('EAN')
        for c in ['PRECO', 'PRECO_DE', 'STATUS', 'URL', 'DATA']:
            t[f'{c}_{rid}'] = t.EAN.map(L[c]).fillna('')
    else:
        open(lg, 'w', encoding='utf-8-sig').write(','.join(LOGC) + '\n')
    t.to_csv(os.path.join(pdir, f'coleta_precos_{rid}.csv'), index=False, encoding='utf-8-sig')
    pd.DataFrame([{'REDE_ID': rid, 'REDE': nome, 'SITE': site + '/', 'BUSCA_SUGERIDA': 'caixa de busca do site com o EAN',
                   'OBS': OBS_REDE[rid]}]).to_csv(os.path.join(pdir, f'rede_{rid}.csv'), index=False, encoding='utf-8-sig')
    ex1 = f'{t.EAN.iloc[0]},{rid},ok,1314.37,1500.00,{site}/produto-exemplo.html,2026-12-03 10:15,sim,Nome do produto como no site,"leve 2 ignorado"'
    ex2 = f'{t.EAN.iloc[1]},{rid},nao_encontrado,,,,2026-12-03 10:17,,,busca por EAN e por nome sem resultado'
    md = (MD.replace('@@NOME@@', nome).replace('@@RID@@', rid).replace('@@SITE@@', site + '/')
            .replace('@@TERMOS@@', ', '.join(f'`{x}`' for x in termos)).replace('@@LOGC@@', ','.join(LOGC))
            .replace('@@EX1@@', ex1).replace('@@EX2@@', ex2)
            .replace('@@OBS_REDE@@', f'\n## Observação sobre esta rede\n{OBS_REDE[rid]}\n' if OBS_REDE[rid] else ''))
    open(os.path.join(pdir, f'PROTOCOLO_{rid}.md'), 'w', encoding='utf-8').write(md)
    print(f'database/raw/semaglutida/redes/agente/{rid}/: 4 arquivos | {(t[f"STATUS_{rid}"] == "").sum()} EAN pendentes de {len(t)}')
