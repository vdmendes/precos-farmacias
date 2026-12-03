# Divergências e pontos de atenção — semaglutida

## 1. 237 x 246 compras do BPS
Os oito grupos de apresentação da tabela do relatório somam 237 compras; o texto sobre marcas fala em 246 compras usadas (122 sem marca identificada). A diferença de 9 compras não foi reconciliada. **Ação:** rodar a contagem de `USO_ESTATISTICA` por grupo em `bps_limpo.csv` e comparar com `bps_resumo.csv`.

## 2. Compras acima do PF: 15%–29% (por grupo) x 2,9% (por marca)
Por grupo, 15% a 29% das compras ficam acima do PF; com marca identificada, só 2,9%. Explicação: 30 das 32 compras acima do PF não têm marca identificada (122 de 246 sem marca). O excesso se concentra onde a informação é pior; não há base para falar em sobrepreço sem checar esses registros um a um.

## 3. Datas diferentes
Varejo de um dia (02/12/2026) contra compras de 2024 a 2026. As compras do Ozivy são de julho a setembro de 2026, mas o varejo atual pode já refletir queda de preço de lançamento.

## 4. Ozivy: governo paga mais que o varejo
Razão de 1,12 a 1,24. O varejo está a 68% do PF; as compras, a 75%–90%. Com 4 a 6 compras por EAN, é conclusão preliminar.

## 5. Comparação por grupo não é o mesmo produto
Onde não há 3 compras da marca, a comparação usa todas as marcas do grupo (marcadores vazados nas figuras) e só vale se o PF do EAN for igual ao PF de referência do grupo. É indicativa.

## 6. ICMS inferido
A UF vem do IP do visitante e a alíquota é inferida do preço do Ozempic/Wegovy (ou do preço "de"). Máximos de varejo acima do PMC de 18% (ex.: R$ 1.355,71 no Ozempic) vêm das redes com 20,5%.

## 7. DPSP não é uma rede só
DSP e Pacheco têm preços diferentes; entram como redes distintas dentro do grupo (mediana do grupo na estatística).

## 8. Correções de curadoria
`database/raw/semaglutida/curadoria/correcoes_precos.csv` (9 linhas) altera status sem mexer nos logs brutos: DSP e Pacheco → ok; Pague Menos e Extrafarma → indisponível (EAN 7891142985200).

## 9. Desconto de laboratório por CPF
Ignorado de propósito (coleta sem login/CPF).
