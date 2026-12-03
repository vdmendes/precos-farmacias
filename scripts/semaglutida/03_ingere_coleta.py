# -*- coding: utf-8 -*-
"""03 - Ingestao dos logs de coleta (passo 5: voce roda no Chrome e salva os logs em raw/).

Entrada  database/raw/semaglutida/redes/vtex/coleta_log_<REDE>.csv      (JS de console, 5 redes VTEX)
         database/raw/semaglutida/redes/agente/<REDE>/coleta_log_<REDE>.csv   (agente do Claude, 4 redes)
         (RAW_REDES=/outra/pasta  muda a raiz de busca; usado nos testes)
Saida    database/processed/semaglutida/precos_redes_semaglutida_log.csv   todas as linhas dos logs, empilhadas (auditoria)
         database/processed/semaglutida/precos_redes_semaglutida.csv       1 linha por EAN x REDE (ultima consulta valida), com PMC e razao
         database/processed/semaglutida/eans_fora_da_cmed.csv              EAN achados nos sites (descoberta) que NAO estao na lista CMED
         database/processed/semaglutida/cobertura_redes.csv                status por rede
Regras   * so conta preco de STATUS ok/indisponivel; 'erro' e 'bloqueado' ficam fora (refazer a coleta)
         * RAZAO_PMC = preco / PMC_MAX_REF (CMED, ICMS 18%). O site cobra o PMC da UF do visitante: a ALIQUOTA_IMPLICITA da
    rede e achada pelo Ozempic/Wegovy (preco = PMC de qual aliquota?) e RAZAO_PMC_UF = preco / PMC dessa aliquota (1,000 = no teto)
  * database/raw/semaglutida/curadoria/correcoes_precos.csv muda o STATUS de linhas especificas (com motivo); o log original fica intacto
         * preco < 35% do PMC -> ALERTA (provavel outra caixa; marcas novas vendem a 40-80% do PMC)
"""
import os, glob
import numpy as np, pandas as pd
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))  # _paths.py fica em scripts/
from _paths import RAW, P, REDES, GRUPOS

raiz = os.environ.get('RAW_REDES') or os.path.join(RAW, 'redes')
d = pd.read_csv(P('eans_semaglutida.csv'), dtype={'EAN': str}, encoding='utf-8-sig')
arqs = sorted(glob.glob(os.path.join(raiz, '**', 'coleta_log_*.csv'), recursive=True))
if not arqs:
    raise SystemExit(f'Nenhum coleta_log_*.csv em {raiz}. Salve os logs em database/raw/semaglutida/redes/vtex/ ou database/raw/semaglutida/redes/agente/<REDE>/.')
L = []
for a in arqs:
    x = pd.read_csv(a, dtype=str, encoding='utf-8-sig').fillna('')
    if 'REDE_ID' in x.columns and 'REDE' not in x.columns:   # formato do agente
        x = x.rename(columns={'REDE_ID': 'REDE'})
    x['ARQUIVO'] = os.path.relpath(a, raiz)
    if 'BUSCA' not in x.columns:
        x['BUSCA'] = 'EAN'; x['TERMO'] = ''; x['NA_LISTA_CMED'] = ''
    L.append(x)
L = pd.concat(L, ignore_index=True).fillna('')
for c in ('PRECO', 'PRECO_DE', 'PRECO_MIN_SELLERS'):
    if c not in L.columns: L[c] = ''
    L[c] = pd.to_numeric(L[c].str.replace(',', '.', regex=False), errors='coerce')
L['EAN'] = L.EAN.str.strip()
L['NA_LISTA_CMED'] = np.where(L.EAN.isin(d.EAN), 'sim', np.where(L.EAN.eq(''), '', 'nao'))
L.to_csv(P('precos_redes_semaglutida_log.csv'), index=False, encoding='utf-8-sig')

# ---- 1 linha por EAN x REDE (busca por EAN; na falta, a do termo) ----
v = L[L.EAN.isin(d.EAN) & L.STATUS.isin(['ok', 'indisponivel', 'nao_encontrado', 'duvida', 'exige_cep'])].copy()
rank = {'ok': 0, 'indisponivel': 1, 'duvida': 2, 'exige_cep': 3, 'nao_encontrado': 4}
v['_r'] = v.STATUS.map(rank); v['_b'] = v.BUSCA.eq('TERMO').astype(int)
v = v.sort_values(['EAN', 'REDE', '_r', '_b', 'DATA']).drop_duplicates(['EAN', 'REDE'], keep='first')
v = v.merge(d[['EAN', 'PRODUTO', 'APRESENTACAO', 'LABORATORIO', 'TIPO_DE_PRODUTO', 'VIA', 'MG_TOTAL_CAIXA', 'PMC_MAX_REF', 'PF_18']], on='EAN', how='left')
# ---- correcoes de curadoria (database/raw/semaglutida/curadoria/correcoes_precos.csv): o log original nunca e editado ----
v['STATUS_ORIGINAL'] = v.STATUS; v['CORRECAO'] = ''
cf = os.path.join(RAW, 'curadoria', 'correcoes_precos.csv')
if os.path.exists(cf):
    C = pd.read_csv(cf, dtype=str, encoding='utf-8-sig').fillna('')
    for _, c in C.iterrows():
        m = v.EAN.eq(c.EAN) & v.REDE.eq(c.REDE)
        v.loc[m, 'STATUS'] = c.STATUS_CORRIGIDO; v.loc[m, 'CORRECAO'] = c.MOTIVO
if 'DISPONIVEL' not in v.columns: v['DISPONIVEL'] = ''
# loja VTEX sem estoque (DISPONIVEL=nao) pode guardar preco antigo: nao entra como preco. No agente, "indisponivel" = preco de listagem (pede CEP): entra.
v['PRECO_VALIDO'] = v.STATUS.isin(['ok', 'indisponivel']) & v.PRECO.notna() & ~v.DISPONIVEL.eq('nao')
v['GRUPO_EMPRESARIAL'] = v.REDE.map(GRUPOS)

# ---- aliquota de ICMS implicita por rede: o site cobra o PMC da UF (IP do visitante). Acha-se pelas marcas de referencia ----
af = P('cmed_semaglutida_aliquotas.csv')
v['RAZAO_PMC'] = (v.PRECO / v.PMC_MAX_REF).round(4)
v['ALIQUOTA_IMPLICITA'] = ''; v['PMC_UF'] = np.nan
if os.path.exists(af):
    A = pd.read_csv(af, dtype={'EAN': str}, encoding='utf-8-sig')
    pm = A[A.TIPO == 'PMC'].pivot_table(index='EAN', columns='ALIQUOTA', values='VALOR')
    for rede, g in v.groupby('REDE'):
        ref = g[g.PRODUTO.isin(['OZEMPIC', 'WEGOVY']) & g.PRECO_VALIDO]
        votos = []
        for _, r in ref.iterrows():
            if r.EAN in pm.index:
                # o preco pode vir com desconto do site (ex.: Pague Menos -1,4%, Pacheco -0,13%): confere PRECO e, se nao bater, PRECO_DE
                for ref_preco in (r.PRECO, r.PRECO_DE):
                    if pd.notna(ref_preco):
                        dif = (pm.loc[r.EAN] - ref_preco).abs()
                        if dif.min() <= 0.05: votos.append(dif.idxmin()); break
        if votos:
            al = pd.Series(votos).mode().iloc[0]
            m = v.REDE.eq(rede)
            v.loc[m, 'ALIQUOTA_IMPLICITA'] = al
            v.loc[m, 'PMC_UF'] = v.loc[m, 'EAN'].map(pm[al])
v['RAZAO_PMC_UF'] = (v.PRECO / v.PMC_UF).round(4)
v['DESCONTO_SITE'] = (1 - v.PRECO / v.PRECO_DE).round(4).where(v.PRECO_VALIDO & (v.PRECO_DE > 0))
v['PRECO_POR_MG'] = (v.PRECO / v.MG_TOTAL_CAIXA).round(4)
rz = v.RAZAO_PMC_UF.fillna(v.RAZAO_PMC / 1.06)   # sem aliquota implicita: tolera 6% (ICMS maior)
v['ALERTA'] = np.select([rz > 1.005, rz < 0.35], ['acima do PMC da UF', 'abaixo de 35% do PMC'], '')
v.loc[v.CORRECAO.ne(''), 'ALERTA'] = ''     # alerta ja tratado na curadoria (motivo em CORRECAO)
cols = ['REDE', 'GRUPO_EMPRESARIAL', 'EAN', 'PRODUTO', 'APRESENTACAO', 'VIA', 'STATUS', 'PRECO', 'PRECO_DE', 'PMC_MAX_REF', 'RAZAO_PMC', 'ALIQUOTA_IMPLICITA', 'PMC_UF', 'RAZAO_PMC_UF', 'DESCONTO_SITE', 'PRECO_VALIDO', 'PRECO_POR_MG',
        'ALERTA', 'DISPONIVEL', 'PRECO_MIN_SELLERS', 'EAN_SITE', 'EAN_CONFIRMADO', 'PRODUTO_SITE', 'SELLER', 'URL', 'DATA', 'OBS', 'STATUS_ORIGINAL', 'CORRECAO', 'ARQUIVO']
for c in cols:
    if c not in v.columns: v[c] = ''
v[cols].sort_values(['EAN', 'REDE']).to_csv(P('precos_redes_semaglutida.csv'), index=False, encoding='utf-8-sig')

# ---- descoberta: EAN fora da CMED ----
f = L[L.STATUS.isin(['ok', 'indisponivel']) & L.EAN.ne('') & ~L.EAN.isin(d.EAN)]
f = f.drop_duplicates(['REDE', 'EAN'])[['REDE', 'EAN', 'PRODUTO_SITE', 'PRECO', 'STATUS', 'URL', 'TERMO', 'OBS', 'DATA']]
# a busca por termo traz tambem suplementos, agulhas etc. (ex.: linha "Semavy Nutri"): so conta como semaglutida o que parece medicamento
medic = f.PRODUTO_SITE.str.contains(r'semaglut|ozempic|wegovy|rybelsus|poviztra|extensior|ozivy|owozy|semaclique|semavy|zempneo|seemasun|orsema', case=False, regex=True)
nao = f.PRODUTO_SITE.str.contains(r'nutri|sach|suplement|prote[ií]na|fibra|agulha|seringa|descart|shake|vitamina', case=False, regex=True)
f = f.assign(CLASSIFICACAO=np.where(medic & ~nao, 'possivel semaglutida (conferir)', 'outro produto/acessorio'))
f.to_csv(P('eans_fora_da_cmed.csv'), index=False, encoding='utf-8-sig')

# ---- cobertura por rede ----
cb = (v.pivot_table(index='REDE', columns='STATUS', values='EAN', aggfunc='nunique', fill_value=0)
        .reindex(columns=list(rank), fill_value=0))
cb['EAN_CONSULTADOS'] = cb.sum(axis=1)
bl = L[L.STATUS.isin(['bloqueado', 'erro'])].groupby('REDE').size()
cb['LINHAS_BLOQUEIO_ERRO'] = bl.reindex(cb.index).fillna(0).astype(int)
dt = L[L.OBS.str.startswith('DESCOBERTA') | L.BUSCA.eq('TERMO')].copy()
dt['_t'] = np.where(dt.TERMO.ne(''), dt.TERMO, dt.OBS.str.extract(r'termo=([^:]+)')[0].fillna(''))
cb['TERMOS_DESCOBERTA'] = [dt[(dt.REDE == r) & dt._t.ne('')]._t.nunique() for r in cb.index]
cb['GRUPO_EMPRESARIAL'] = [GRUPOS.get(r, '') for r in cb.index]
cb['ALIQUOTA_IMPLICITA'] = v.groupby('REDE').ALIQUOTA_IMPLICITA.first().reindex(cb.index)
cb['MODO'] = [REDES.get(r, ('', '', '?'))[2] for r in cb.index]
cb.to_csv(P('cobertura_redes.csv'), encoding='utf-8-sig')

print(f'{len(arqs)} logs | {len(L)} linhas | {v.EAN.nunique()} EAN da CMED consultados')
print(cb.to_string())
print(f"\nEAN com preco valido em >=1 rede: {v[v.PRECO_VALIDO].EAN.nunique()} de {len(d)}")
print(f"EAN fora da CMED achados nos sites: {f[f.CLASSIFICACAO.str.startswith('possivel')].EAN.nunique()} possivel semaglutida | {f[~f.CLASSIFICACAO.str.startswith('possivel')].EAN.nunique()} outros produtos/acessorios")
print(f'alertas de preco: {(v.ALERTA != "").sum()}')
