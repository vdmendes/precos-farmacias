# -*- coding: utf-8 -*-
"""04 - Investigacao dos EAN de semaglutida na tabela da CMED (lista oficial de 09/09/2026).

Entrada  database/processed/semaglutida/eans_semaglutida.csv (do 01) + lista CMED completa (para conferir duplicidade de EAN e comparadores)
Saida    database/processed/semaglutida/cmed_semaglutida_aliquotas.csv   EAN x aliquota de ICMS: PF e PMC (13 aliquotas da lista)
         database/processed/semaglutida/cmed_semaglutida_investigacao.csv 1 linha por EAN: preco/mg, indice vs referencia, flags
         database/processed/semaglutida/cmed_semaglutida_resumo.csv       resumo por nome comercial
Perguntas respondidas
  1. Cada EAN esta na CMED, em qual campo (EAN 1/2/3) e com qual GGREM? Algum EAN repete em outro produto?
  2. PF, PMVG (PF x (1-CAP), so se CAP=Sim) e PMC por embalagem; faixa de PMC entre UFs (aliquotas 12% a 23%).
  3. Preco por mg e por dose-mes: o quanto os novos entrantes ficam abaixo da referencia (Ozempic/Wegovy)?
  4. Comercializacao informada em 2025 (campo da CMED) e tipo de produto (biologico, novo, similar).
"""
import re
import numpy as np, pandas as pd
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))  # _paths.py fica em scripts/
from _paths import cmed_xlsx, P

CAP = 0.2155
d = pd.read_csv(P('eans_semaglutida.csv'), dtype={'EAN': str, 'GGREM': str}, encoding='utf-8-sig')
TXT = ['SUBSTÂNCIA', 'CÓDIGO GGREM', 'EAN 1', 'EAN 2', 'EAN 3', 'CAP']
o = pd.read_excel(cmed_xlsx(), sheet_name='Planilha1', skiprows=41, converters={k: str for k in TXT})
o.columns = [str(c).strip() for c in o.columns]
num = lambda s: pd.to_numeric(s.astype(str).str.strip().str.replace('.', '', regex=False).str.replace(',', '.', regex=False), errors='coerce')

# 1) EAN repetido em outro produto da lista inteira?
longo = o.melt(id_vars=['CÓDIGO GGREM', 'PRODUTO', 'SUBSTÂNCIA'], value_vars=['EAN 1', 'EAN 2', 'EAN 3'], value_name='EAN').query("EAN.str.fullmatch('\\\\d{8,14}', na=False)")
rep = longo.groupby('EAN')['CÓDIGO GGREM'].nunique()
d['EAN_EM_N_GGREM'] = d.EAN.map(rep).fillna(0).astype(int)
d['EAN_REPETIDO_OUTRO_PRODUTO'] = d.EAN.map(longo[~longo.SUBSTÂNCIA.str.contains('SEMAGLUTIDA', na=False)].groupby('EAN').size()).fillna(0).astype(int) > 0

# 2) precos em todas as aliquotas
ali = [c for c in o.columns if re.fullmatch(r'(PF|PMC) \d+(,\d)? ?%', c.replace('  ', ' ').strip())]
s = o[o['SUBSTÂNCIA'].str.contains('SEMAGLUTIDA', na=False)].copy()
s['EANS'] = s[['EAN 1', 'EAN 2', 'EAN 3']].values.tolist()
l = []
for _, r in s.iterrows():
    for e in r.EANS:
        e = str(e).strip()
        if e in set(d.EAN):
            for c in ali:
                v = num(pd.Series([r[c]]))[0]
                l.append({'EAN': e, 'PRODUTO': r.PRODUTO, 'TIPO': c.split()[0], 'ALIQUOTA': c.split(' ', 1)[1].strip().replace(' ', ''), 'VALOR': v})
al = pd.DataFrame(l)
al.to_csv(P('cmed_semaglutida_aliquotas.csv'), index=False, encoding='utf-8-sig')
w = al[~al.ALIQUOTA.str.contains('ALC')].pivot_table(index='EAN', columns=['TIPO', 'ALIQUOTA'], values='VALOR')
pmc = w['PMC'].apply(pd.to_numeric)
d['PMC_MIN_UF'] = d.EAN.map(pmc.min(axis=1)); d['PMC_MAX_UF'] = d.EAN.map(pmc.max(axis=1))
d['PMC_0'] = d.EAN.map(pmc.get('0%'))
d['PMVG'] = np.where(d.CAP.astype(str).str.strip().eq('Sim'), (d.PF_18 * (1 - CAP)).round(2), np.nan)

# 3) preco por mg e por dose-mes; indice contra a referencia (mesma via e mesma concentracao)
d['PMC_POR_MG'] = (d.PMC_18 / d.MG_TOTAL_CAIXA).round(3)
d['PF_POR_MG'] = (d.PF_18 / d.MG_TOTAL_CAIXA).round(3)
KEY = ['VIA', 'CONC_MG_ML', 'ML_CANETA', 'CANETAS_CAIXA', 'MG_COMPRIMIDO', 'COMPRIMIDOS_CAIXA']
ref = d[d.PRODUTO.isin(['OZEMPIC', 'WEGOVY', 'RYBELSUS'])].groupby(KEY, dropna=False).PMC_18.min().rename('PMC_REF').reset_index()
d = d.merge(ref, on=KEY, how='left')
d['INDICE_VS_REF'] = (d.PMC_18 / d.PMC_REF).round(3)
d['EH_REFERENCIA'] = d.PRODUTO.isin(['OZEMPIC', 'WEGOVY', 'RYBELSUS', 'POVIZTRA', 'EXTENSIOR'])   # marcas do Novo Nordisk
d['COMERCIALIZADO_2025'] = d.COMERCIALIZACAO_2025.eq('Sim')
d.to_csv(P('cmed_semaglutida_investigacao.csv'), index=False, encoding='utf-8-sig')

r = d.groupby(['PRODUTO', 'LABORATORIO', 'TIPO_DE_PRODUTO', 'VIA']).agg(
    N_EAN=('EAN', 'nunique'), PMC_MIN=('PMC_18', 'min'), PMC_MAX=('PMC_18', 'max'), PMC_MG_MIN=('PMC_POR_MG', 'min'),
    PMC_MG_MAX=('PMC_POR_MG', 'max'), INDICE_VS_REF_MED=('INDICE_VS_REF', 'median'), COMERCIALIZADO_2025=('COMERCIALIZADO_2025', 'any')).reset_index()
r.to_csv(P('cmed_semaglutida_resumo.csv'), index=False, encoding='utf-8-sig')

pd.set_option('display.width', 220, 'display.max_columns', 30)
print(f'{len(d)} EAN | EAN em >1 GGREM: {(d.EAN_EM_N_GGREM > 1).sum()} | repetidos em outro produto: {d.EAN_REPETIDO_OUTRO_PRODUTO.sum()}')
print(f'aliquotas lidas: {sorted(set(al.ALIQUOTA))}')
print(r.round(2).to_string())
print('\nComercializado em 2025 (campo CMED):', d[d.COMERCIALIZADO_2025].PRODUTO.value_counts().to_dict())
