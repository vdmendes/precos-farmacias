# -*- coding: utf-8 -*-
"""05 - Banco de Precos em Saude (compras publicas, Compras.gov.br) x EAN/CMED de semaglutida.

Entrada  database/raw/semaglutida/bps/bps_precos_semaglutida.tsv, database/raw/semaglutida/bps/bps_catmat_semaglutida.csv   (coleta_bps_navegador.js)
         database/processed/semaglutida/eans_semaglutida.csv                                           (01)
Saida    database/processed/semaglutida/bps_limpo.csv            compra a compra, com flags e a referencia CMED
         database/processed/semaglutida/bps_resumo.csv           1 linha por grupo (via x concentracao x volume): estatisticas e razao ao PF
         database/processed/semaglutida/bps_x_cmed_por_ean.csv   1 linha por EAN: o que o setor publico pagou pelo grupo do EAN
O BPS NAO tem EAN. O vinculo e por CATMAT (concentracao) + volume da caneta (CAPACIDADE_UNID) + marca (texto livre).
  injetavel: preco por CANETA (UNID_FORNEC=TBTE); oral: preco por COMPRIMIDO (UNID_FORNEC=COMPR)
  CATMAT: 611245=0,68 | 462141=1,34 | 611246=2,27 | 611249=3,2 mg/mL ; 478272=3 | 478273=7 | 478271=14 mg (oral)
Referencia: PF 18% do produto de referencia (Ozempic/Wegovy/Poviztra/Rybelsus). Nenhum EAN tem CAP nem Convenio 87
(nao ha PMVG nem isencao de ICMS na lista): PF e o teto de venda ao governo.
Regras de qualidade (flags, nada e apagado): UNID_INCOMPATIVEL, CATMAT_INCONSISTENTE, ERRO_ESCALA (< 5% ou > 5x o PF), OUTLIER
(IQR 1,5, por grupo, so entre as linhas validas; regra da NT 13/2025-DESID).
"""
import re
import numpy as np, pandas as pd
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))  # _paths.py fica em scripts/
from _paths import RAW, RAW_COMUM, P
import os

CONC = {'611245': 0.68, '462141': 1.34, '611246': 2.27, '611249': 3.2}
ORAL = {'478272': 3, '478273': 7, '478271': 14}
b = pd.read_csv(os.path.join(RAW, 'bps', 'bps_precos_semaglutida.tsv'), sep='\t', dtype=str, encoding='utf-8-sig').fillna('')
for c in ('QUANTIDADE', 'PRECO_UNITARIO', 'CAPACIDADE_UNID'):
    b[c] = pd.to_numeric(b[c], errors='coerce')
b['VALOR'] = b.QUANTIDADE * b.PRECO_UNITARIO
b['DATA_COMPRA'] = pd.to_datetime(b.DATA_COMPRA); b['ANO'] = b.DATA_COMPRA.dt.year
b['VIA'] = np.where(b.CATMAT.isin(ORAL), 'oral', 'injetavel')
b['CONC_MG_ML'] = b.CATMAT.map(CONC); b['MG_COMPRIMIDO'] = b.CATMAT.map(ORAL)
# volume da caneta: informado; senao o unico volume da CMED para a concentracao (0,68 -> 1,5 | 2,27 e 3,2 -> 3); 1,34 fica sem volume
unico = {0.68: 1.5, 2.27: 3.0, 3.2: 3.0}
b['ML_CANETA'] = np.where(b.VIA.eq('injetavel') & b.CAPACIDADE_UNID.gt(0), b.CAPACIDADE_UNID, np.nan)
b['ML_INFERIDO'] = b.VIA.eq('injetavel') & b.ML_CANETA.isna() & b.CONC_MG_ML.isin(unico)
b.loc[b.ML_INFERIDO, 'ML_CANETA'] = b.loc[b.ML_INFERIDO, 'CONC_MG_ML'].map(unico)

# marca normalizada (texto livre de MARCA + descricao + fornecedor)
def marca(r):
    t = ' '.join([r.MARCA, r.DESCRICAO_DETALHADA]).lower()
    for k, n in [('wegovy', 'WEGOVY'), ('ozempic', 'OZEMPIC'), ('poviztra', 'POVIZTRA'), ('extensior', 'EXTENSIOR'), ('rybelsus', 'RYBELSUS'),
                 ('ozivy', 'OZIVY'), ('semaclique', 'SEMACLIQUE'), ('owozy', 'OWOZY'), ('semavy', 'SEMAVY'), ('zempneo', 'ZEMPNEO'),
                 ('seemasun', 'SEEMASUN'), ('orsema', 'ORSEMA')]:
        if k in t: return n
    m = r.MARCA.strip().lower()
    if m in ('ems', 'ems s/a', 'ems s.a.'): return 'OZIVY (EMS, provavel)'
    if m.startswith('euro'): return 'EXTENSIOR (Eurofarma, provavel)'
    if m.startswith('novo') : return 'NOVO NORDISK (sem marca)'
    return ''
b['MARCA_NORM'] = b.apply(marca, axis=1)

# referencia CMED (PF 18%) do produto de referencia
d = pd.read_csv(P('eans_semaglutida.csv'), dtype={'EAN': str}, encoding='utf-8-sig')
refm = d[d.PRODUTO.isin(['OZEMPIC', 'WEGOVY', 'POVIZTRA', 'RYBELSUS'])]
inj = refm[refm.VIA.eq('injetavel')].groupby(['CONC_MG_ML', 'ML_CANETA']).agg(PF_REF=('PF_18', 'max'), PMC_REF=('PMC_18', 'max')).reset_index()
b = b.merge(inj, on=['CONC_MG_ML', 'ML_CANETA'], how='left')
# 1,34 sem volume: os dois volumes tem o mesmo PF/PMC nos produtos de referencia (979,80 / 1.314,37)
m134 = b.VIA.eq('injetavel') & b.CONC_MG_ML.eq(1.34) & b.PF_REF.isna()
x134 = inj[inj.CONC_MG_ML.eq(1.34)]
if x134.PF_REF.nunique() == 1:
    b.loc[m134, ['PF_REF', 'PMC_REF']] = [x134.PF_REF.iloc[0], x134.PMC_REF.iloc[0]]
orl = refm[refm.VIA.eq('oral')].copy(); orl['PF_UN'] = orl.PF_18 / orl.COMPRIMIDOS_CAIXA; orl['PMC_UN'] = orl.PMC_18 / orl.COMPRIMIDOS_CAIXA
orl = orl.groupby('MG_COMPRIMIDO').agg(PF_UN=('PF_UN', 'median'), PMC_UN=('PMC_UN', 'median')).reset_index()
b = b.merge(orl, on='MG_COMPRIMIDO', how='left')
b['PF_REF'] = b.PF_REF.fillna(b.PF_UN); b['PMC_REF'] = b.PMC_REF.fillna(b.PMC_UN)
b = b.drop(columns=['PF_UN', 'PMC_UN'])
# volume fora da grade da CMED (ex.: 0,68 mg/mL x 3 mL): usa o PF da concentracao (uma so combinacao de referencia existe)
fb = refm[refm.VIA.eq('injetavel')].groupby('CONC_MG_ML').PF_18.max()
fbp = refm[refm.VIA.eq('injetavel')].groupby('CONC_MG_ML').PMC_18.max()
sem = b.VIA.eq('injetavel') & b.PF_REF.isna()
b['VOLUME_FORA_DA_CMED'] = sem & b.ML_CANETA.notna()
b.loc[sem, 'PF_REF'] = b.loc[sem, 'CONC_MG_ML'].map(fb); b.loc[sem, 'PMC_REF'] = b.loc[sem, 'CONC_MG_ML'].map(fbp)
# PF no ICMS da UF compradora: PF(a) = PF18 x (1-0,18)/(1-a)  (confere com a lista: 1.355,71/1.314,37 = 1,0314 em 20,5%)
al = pd.read_csv(os.path.join(RAW_COMUM, 'aliquotas_icms_uf.csv'), dtype=str, encoding='utf-8-sig')
al = al[~al.SIGLA_UF.str.contains('-')]
al['ALIQ_UF'] = al.ALIQUOTA_ICMS.str.replace('%', '').str.replace(',', '.').astype(float) / 100
b = b.merge(al[['SIGLA_UF', 'ALIQ_UF']].rename(columns={'SIGLA_UF': 'UF'}), on='UF', how='left')
b['PF_UF'] = (b.PF_REF * 0.82 / (1 - b.ALIQ_UF)).round(4)
b['RAZAO_PF'] = (b.PRECO_UNITARIO / b.PF_REF).round(4)
b['RAZAO_PF_UF'] = (b.PRECO_UNITARIO / b.PF_UF).round(4)

# flags de qualidade
inj_ = b.VIA.eq('injetavel'); or_ = b.VIA.eq('oral')
b['UNID_INCOMPATIVEL'] = (inj_ & ~b.UNID_FORNEC.eq('TBTE')) | (or_ & b.UNID_FORNEC.eq('COMPR') & b.PRECO_UNITARIO.gt(100))
b['CATMAT_INCONSISTENTE'] = or_ & (b.UNID_FORNEC.eq('TBTE') | b.MARCA_NORM.isin(['WEGOVY', 'OZEMPIC']))     # CATMAT oral com caneta/marca injetavel
b['ERRO_ESCALA'] = b.RAZAO_PF_UF.lt(0.05) | b.RAZAO_PF_UF.gt(5)
b['VALIDA'] = ~(b.UNID_INCOMPATIVEL | b.CATMAT_INCONSISTENTE | b.ERRO_ESCALA) & b.PRECO_UNITARIO.gt(0)
b['GRUPO'] = np.where(or_, 'oral ' + b.MG_COMPRIMIDO.astype('Int64').astype(str) + ' mg (por comprimido)',
                      'inj ' + b.CONC_MG_ML.astype(str) + ' mg/mL' + np.where(b.ML_CANETA.notna(), ' x ' + b.ML_CANETA.astype(str) + ' mL', ' (volume n/i)') + ' (por caneta)')
def iqr(s):
    if len(s) < 5: return pd.Series(False, index=s.index)
    q1, q3 = s.quantile([.25, .75]); i = q3 - q1
    return pd.Series(False, index=s.index) if i == 0 else ~s.between(q1 - 1.5 * i, q3 + 1.5 * i)
b['OUTLIER'] = False
v = b[b.VALIDA]
b.loc[v.index, 'OUTLIER'] = v.groupby('GRUPO').PRECO_UNITARIO.transform(iqr).astype(bool)
b['USO_ESTATISTICA'] = b.VALIDA & ~b.OUTLIER
b.to_csv(P('bps_limpo.csv'), index=False, encoding='utf-8-sig')

def resumo(g):
    w = g.QUANTIDADE.sum()
    return pd.Series({'N_COMPRAS': len(g), 'N_ORGAOS': g.UASG.nunique(), 'N_UF': g.UF.nunique(), 'QUANTIDADE': w,
        'MIN': g.PRECO_UNITARIO.min(), 'P25': g.PRECO_UNITARIO.quantile(.25), 'MEDIANA': g.PRECO_UNITARIO.median(),
        'P75': g.PRECO_UNITARIO.quantile(.75), 'MAX': g.PRECO_UNITARIO.max(), 'MEDIA_POND': g.VALOR.sum() / w if w else np.nan,
        'VALOR_TOTAL': g.VALOR.sum(), 'PF_REF': g.PF_REF.iloc[0], 'PMC_REF': g.PMC_REF.iloc[0],
        'RAZAO_PF_MEDIANA': g.PRECO_UNITARIO.median() / g.PF_REF.iloc[0], 'RAZAO_PF_POND': (g.VALOR.sum() / w) / g.PF_REF.iloc[0] if w else np.nan,
        'RAZAO_PF_UF_MEDIANA': g.RAZAO_PF_UF.median(), 'PCT_COMPRAS_ACIMA_PF': (g.RAZAO_PF_UF > 1.0005).mean(), 'N_ACIMA_PF': int((g.RAZAO_PF_UF > 1.0005).sum()), 'ULTIMA_COMPRA': g.DATA_COMPRA.max().date()})
u = b[b.USO_ESTATISTICA]
r = u.groupby(['VIA', 'GRUPO']).apply(resumo, include_groups=False).reset_index()
r.round(4).to_csv(P('bps_resumo.csv'), index=False, encoding='utf-8-sig')

rm = u[u.MARCA_NORM.ne('')].assign(MARCA_BASE=u.MARCA_NORM.str.split(' ').str[0]).groupby(['MARCA_BASE', 'VIA']).apply(resumo, include_groups=False).reset_index()
rm.round(4).to_csv(P('bps_resumo_marca.csv'), index=False, encoding='utf-8-sig')
# por EAN: o grupo do EAN (mesma via, concentracao, volume) -- para EAN de 1,34 mg/mL o volume e comparado por volume e sem volume
def grupo_ean(e):
    if e.VIA == 'oral': return 'oral %d mg (por comprimido)' % int(e.MG_COMPRIMIDO)
    return 'inj %s mg/mL x %s mL (por caneta)' % (e.CONC_MG_ML, e.ML_CANETA)
d['GRUPO'] = d.apply(grupo_ean, axis=1)
d['CANETAS_CAIXA'] = pd.to_numeric(d.CANETAS_CAIXA, errors='coerce')
rr = r.set_index('GRUPO')
cols = ['N_COMPRAS', 'N_ORGAOS', 'QUANTIDADE', 'MIN', 'P25', 'MEDIANA', 'P75', 'MAX', 'MEDIA_POND', 'ULTIMA_COMPRA']
out = d[['PRIORIDADE', 'EAN', 'PRODUTO', 'APRESENTACAO', 'LABORATORIO', 'TIPO_DE_PRODUTO', 'VIA', 'CANETAS_CAIXA', 'COMPRIMIDOS_CAIXA', 'PF_18', 'PMC_18', 'GRUPO']].copy()
for c in cols: out['BPS_' + c] = out.GRUPO.map(rr[c])
# preco BPS por EMBALAGEM CMED (caneta x canetas/caixa; comprimido x comprimidos/caixa)
mult = np.where(out.VIA.eq('oral'), pd.to_numeric(out.COMPRIMIDOS_CAIXA, errors='coerce'), out.CANETAS_CAIXA)
out['BPS_MEDIANA_POR_EMBALAGEM'] = (out.BPS_MEDIANA * mult).round(2)
out['PF_18'] = pd.to_numeric(out.PF_18); out['PMC_18'] = pd.to_numeric(out.PMC_18)
out['RAZAO_BPS_PF'] = (out.BPS_MEDIANA_POR_EMBALAGEM / out.PF_18).round(3)
out['TEM_COMPRA_NO_BPS'] = out.BPS_N_COMPRAS.notna()
# apoio por marca (texto livre): compras do mesmo grupo cuja marca normalizada e o produto do EAN
u2 = u.assign(PRODUTO=u.MARCA_NORM.str.split(' ').str[0])
mc = u2.groupby(['GRUPO', 'PRODUTO']).agg(BPS_N_MARCA=('QUANTIDADE', 'size'), BPS_MEDIANA_MARCA=('PRECO_UNITARIO', 'median')).reset_index()
out = out.merge(mc, on=['GRUPO', 'PRODUTO'], how='left')
out.to_csv(P('bps_x_cmed_por_ean.csv'), index=False, encoding='utf-8-sig')

pd.set_option('display.width', 250, 'display.max_columns', 30, 'display.max_rows', 100)
print(f'{len(b)} compras | validas {int(b.VALIDA.sum())} | outliers {int(b.OUTLIER.sum())} | usadas {int(b.USO_ESTATISTICA.sum())}')
print('excluidas: unid incompativel %d | catmat inconsistente %d | erro de escala %d' % (b.UNID_INCOMPATIVEL.sum(), b.CATMAT_INCONSISTENTE.sum(), b.ERRO_ESCALA.sum()))
print(r[['GRUPO', 'N_COMPRAS', 'N_ORGAOS', 'QUANTIDADE', 'MIN', 'MEDIANA', 'MAX', 'PF_REF', 'RAZAO_PF_MEDIANA', 'RAZAO_PF_UF_MEDIANA', 'N_ACIMA_PF', 'PCT_COMPRAS_ACIMA_PF']].round(3).to_string())
print('\nEAN com compras no BPS (pelo grupo):', int(out.TEM_COMPRA_NO_BPS.sum()), 'de', len(out))
print('MARCA_NORM:', b.MARCA_NORM.replace('', '(sem marca)').value_counts().to_dict())
