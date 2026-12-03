# Coleta de preços de SEMAGLUTIDA — Droga Raia (RAIA)

Você é um agente coletando preços de medicamentos no site **https://www.drogaraia.com.br/**, nesta aba anônima.
Os arquivos anexados são:

- `coleta_precos_RAIA.csv`: a lista de apresentações de semaglutida (1 linha por EAN, 48 no total).
- `rede_RAIA.csv`: os dados da rede.
- `coleta_log_RAIA.csv`: o log, onde você registra cada consulta.

**Objetivo:** o preço de venda ao público que um **visitante anônimo** vê no site, sem
login, sem CEP, sem CPF e sem convênio.

## Antes de começar
- Use **só esta aba**, dentro da janela anônima, e apenas o site https://www.drogaraia.com.br/.
- **Não informe CEP nem localização.** Se o site pedir, feche o aviso sem preencher.
  Se o navegador pedir permissão de localização, **bloqueie**.
- Não faça login, não informe CPF nem e-mail, e não ative convênio, fidelidade ou PBM.
- Semaglutida é de **tarja vermelha com retenção de receita**: o site pode exibir o preço e pedir receita só no
  carrinho. **Não finalize compra nem envie receita.** Registre o preço de vitrine.

## Parte 1 — por EAN
Consulte as linhas de `coleta_precos_RAIA.csv` com `STATUS_RAIA` **vazio**, em ordem crescente de
`PRIORIDADE`. Pule as que já têm status.

Faça **todas** as linhas pendentes nesta conversa, sem esperar resposta entre elas. A cada 20 EANs,
**entregue o arquivo `coleta_log_RAIA.csv` completo para download** (todas as linhas que já estavam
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
Busque, um por vez, os termos: **`semaglutida`, `extensior`, `orsema`, `owozy`, `ozempic`, `ozivy`, `poviztra`, `rybelsus`, `seemasun`, `semaclique`, `semavy`, `wegovy`, `zempneo`**. Para cada termo, percorra só a **primeira página** de resultados.
Para cada produto de semaglutida que aparecer **com um EAN que NÃO está** em `coleta_precos_RAIA.csv`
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
EAN,REDE_ID,STATUS,PRECO,PRECO_DE,URL,DATA,EAN_CONFIRMADO,PRODUTO_SITE,OBS
7897705202548,RAIA,ok,1314.37,1500.00,https://www.drogaraia.com.br/produto-exemplo.html,2026-12-03 10:15,sim,Nome do produto como no site,"leve 2 ignorado"
7897705203668,RAIA,nao_encontrado,,,,2026-12-03 10:17,,,busca por EAN e por nome sem resultado
```
- `REDE_ID` é sempre `RAIA`.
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

## Observação sobre esta rede
Itens de "Loja parceira" (marketplace): registre o preço normalmente e escreva `loja parceira` em OBS. No PFPB (set/2026) o grupo RD bloqueou a coleta (Akamai): ao primeiro bloqueio, pare e entregue o log.
