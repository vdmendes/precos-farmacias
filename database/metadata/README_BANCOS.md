# Bancos de dados do projeto `precos-farmacias`

Preços de medicamentos em três fontes: **CMED** (preço regulado), **redes de farmácia** (preço de vitrine na internet) e **BPS/SIASG** (preço pago pelo setor público). Hoje a base cobre a **semaglutida**; cada novo fármaco entra em uma subpasta própria (ver "Como entra um novo fármaco").

Os dicionários de dados (coluna a coluna) estão em [`dicionarios/`](dicionarios/), um CSV por tabela, com tipo, % de preenchimento, exemplo e descrição. O índice está em [`dicionarios/_indice.csv`](dicionarios/_indice.csv). Para regerar depois de mudar uma tabela: `python3 scripts/gera_dicionarios.py` (falha se alguma coluna ficar sem descrição).

## 1. Estrutura

```
database/
  raw/
    _comum/                 fontes compartilhadas entre fármacos (alíquotas de ICMS por UF; CMED, se copiada)
    semaglutida/
      redes/vtex/           logs das 5 redes com API pública + o JS de coleta
      redes/agente/<REDE>/  protocolo, planilha de trabalho e log das 4 redes sem API
      bps/                  compras públicas (Compras.gov.br / SIASG) e lista de CATMAT
      curadoria/            correções manuais de status, com motivo
  processed/
    semaglutida/            tudo que os scripts geram (refazível a partir do raw)
  metadata/                 este arquivo e os dicionários
```

Regra: `raw` é a fonte, nunca editada (correções ficam em `curadoria/`); `processed` pode ser apagado e regerado pelos scripts; a lista CMED completa (12 MB) não é copiada, os scripts a procuram em `../PFPB-orcamento-pessoal/...`.

## 2. Os três bancos e a granularidade

| Banco | Tabelas principais | Granularidade | Chave |
|---|---|---|---|
| **CMED** (lista oficial de 09/09/2026) | `eans_semaglutida`, `cmed_semaglutida_investigacao`, `cmed_semaglutida_aliquotas`, `cmed_semaglutida_resumo` | 1 linha por **EAN** (48); `aliquotas` = EAN × tipo (PF/PMC) × alíquota; `resumo` = produto × laboratório × via | `EAN` |
| **Redes** (coleta no Chrome) | `precos_redes_semaglutida_log` (auditoria), `precos_redes_semaglutida` (consolidada), `cobertura_redes`, `eans_fora_da_cmed` | log: 1 linha por consulta (EAN ou termo) × rede; consolidada: 1 linha por **EAN × REDE** (48 × 9 = 432); cobertura: 1 por rede | `EAN` + `REDE` |
| **BPS** (compras públicas) | `bps_limpo`, `bps_resumo`, `bps_resumo_marca`, `bps_x_cmed_por_ean` | `limpo`: 1 linha por **item de compra** (278); `resumo`: 1 por **grupo** (via × concentração × volume); `x_cmed_por_ean`: 1 por EAN | `ID_COMPRA` + `ITEM`; `GRUPO` |

Tabelas de apoio: `termos_busca` (13 termos da busca por descoberta), `aliquotas_icms_uf` (UF → alíquota, 1 por UF), `correcoes_precos` (REDE × EAN).

## 3. Como as tabelas se relacionam

```
                       ┌────────────── eans_semaglutida (48 EAN) ──────────────┐
                       │  PF_18, PMC_18, PMC_MAX_REF, via, concentração,       │
                       │  volume, canetas/comprimidos por caixa                │
                       └───────┬───────────────────────────────┬───────────────┘
                          EAN  │                               │ GRUPO (via + conc. + volume)
        cmed_semaglutida_aliquotas                              │   (o BPS não tem EAN)
        (PF/PMC em 13 alíquotas) ──┐                            │
                                   │ PMC na alíquota            ▼
                                   │ implícita             bps_limpo ── bps_resumo ── bps_x_cmed_por_ean
   precos_redes_semaglutida ◄──────┘                       (278 compras)             (volta ao EAN)
   (EAN × REDE; PRECO / PMC_UF)                                  ▲
        ▲        ▲                                               │ UF compradora
        │        └── correcoes_precos (REDE, EAN)                aliquotas_icms_uf
        │                                                         (PF ajustado ao ICMS da UF)
   precos_redes_semaglutida_log  ◄── coleta_log_<REDE>.csv (raw, 9 arquivos)
```

- **CMED ↔ redes:** por `EAN`. O site confirma o EAN (`EAN_CONFIRMADO`); EAN achados em busca por termo que não estão na CMED vão para `eans_fora_da_cmed`.
- **CMED ↔ BPS:** **não há EAN no BPS**. A ligação é por `GRUPO`: o CATMAT define a concentração (injetável) ou a dose (oral), o volume da caneta vem do cadastro ou é inferido, e a marca é texto livre normalizado (`MARCA_NORM`). Por isso `bps_x_cmed_por_ean` repete o mesmo resultado do grupo para todos os EAN do grupo.
- **Redes ↔ ICMS:** o site cobra o PMC da UF do visitante (pelo IP). `ALIQUOTA_IMPLICITA` é inferida pelo Ozempic/Wegovy de cada rede e dá o `PMC_UF` usado em `RAZAO_PMC_UF`.
- **Redes ↔ grupo empresarial:** `GRUPO_EMPRESARIAL` agrupa as nove redes em seis. Redes do mesmo grupo repetem catálogo e, em geral, preço (RD: Raia e Drogasil; Pague Menos: Pague Menos e Extrafarma). DSP e Pacheco, do grupo DPSP, têm catálogo igual mas descontos diferentes. As contagens do relatório são por grupo.
- **BPS ↔ ICMS:** a `UF` da unidade compradora dá o `PF_UF` = `PF_REF` × 0,82 / (1 − alíquota da UF).

## 4. Fluxo (scripts em `scripts/semaglutida/`)

| Passo | Script | Lê | Escreve |
|---|---|---|---|
| 1 | `01_eans_semaglutida.py` | lista CMED | `eans_semaglutida`, `termos_busca` |
| 2 | `02_pacotes_chrome.py` | passo 1 | JS das redes VTEX e protocolos das redes de agente, em `raw/.../redes/` |
| — | coleta no Chrome (manual) | JS / protocolos | `coleta_log_<REDE>.csv`, `bps_*.tsv` em `raw/` |
| 3 | `03_ingere_coleta.py` | logs + curadoria | `precos_redes_semaglutida(_log)`, `cobertura_redes`, `eans_fora_da_cmed` |
| 4 | `04_cmed_investigacao.py` | passo 1 + lista CMED | `cmed_semaglutida_*` |
| 5 | `05_bps_investigacao.py` | BPS + passo 1 + ICMS por UF | `bps_*` |
| — | `gera_dicionarios.py` | todas as tabelas | `metadata/dicionarios/` |

## 5. Regras que valem para toda a análise

- **Preço válido** (`PRECO_VALIDO`): status `ok` ou `indisponivel` com preço de vitrine, e `DISPONIVEL` diferente de `nao`. Preço sem estoque é preço antigo e fica fora.
- **Desconto de laboratório (CPF)** é ignorado de propósito: vale o preço de vitrine sem login. Se aparece, fica em `OBS`.
- **Teto público:** nenhum EAN de semaglutida tem CAP, Convênio 87 ou ICMS 0%. Não existe PMVG; o teto das compras públicas é o PF.
- **Qualidade do BPS:** flags `UNID_INCOMPATIVEL`, `CATMAT_INCONSISTENTE`, `ERRO_ESCALA` e `OUTLIER` (IQR 1,5 por grupo, regra da NT 13/2025-DESID). Nada é apagado; só `USO_ESTATISTICA` entra nos resumos.
- **Curadoria:** `correcoes_precos.csv` troca o status de uma linha sem mexer no log; o status original fica em `STATUS_ORIGINAL`.

## 6. Limites conhecidos

- A coleta é um retrato de um dia (02/12/2026), de um IP, sem login. A UF e o ICMS vêm do IP do visitante e a alíquota implícita é uma inferência.
- Só 25 dos 48 EAN têm preço válido em alguma rede; os 23 restantes não são vendidos online, ou não foram achados pela API pública e pelo agente.
- O BPS não tem EAN: a comparação com a CMED é por grupo, e a marca é texto livre.
- A CMED cadastrou o Semavy de 1,5 mL com o mesmo PMC do de 3 mL (R$ 1.314,37), e o mercado pratica cerca de 31% dele. É um teto frouxo, não erro de coleta.

## 7. Como entra um novo fármaco

1. Crie `database/raw/<substancia>/`, `database/processed/<substancia>/` e `outputs/{apresentacao,relatorios,estatisticas}/<substancia>/`.
2. Copie `scripts/semaglutida/` para `scripts/<substancia>/` e ajuste o filtro de substância, a regra de via/concentração e o mapa CATMAT. `scripts/_paths.py` já usa a variável `SUBSTANCIA`.
3. Rode com `SUBSTANCIA=<substancia> python3 scripts/<substancia>/01_....py` e siga a mesma sequência.
4. As fontes comuns (ICMS por UF, lista CMED, cadastro das redes em `_paths.py`) são reaproveitadas. Rode `gera_dicionarios.py` com a nova substância e acrescente as tabelas novas ao mapa `T`.
