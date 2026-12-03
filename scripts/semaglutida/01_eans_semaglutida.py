# -*- coding: utf-8 -*-
"""01 - Todos os EAN de SEMAGLUTIDA na lista oficial da CMED (carga 09/09/2026).

Entrada  lista CMED (ver _paths.cmed_xlsx), aba Planilha1
         database/raw/semaglutida/curadoria/eans_extra.csv   (opcional) EAN que nao estao na CMED mas voce quer buscar:
                                        colunas EAN, PRODUTO, APRESENTACAO, LABORATORIO, OBS
Saida    database/processed/semaglutida/eans_semaglutida.csv  1 linha por EAN (os 3 campos EAN 1/2/3 da CMED viram linhas)
         database/processed/semaglutida/termos_busca.csv      nomes comerciais + termos para a busca por descoberta nos sites
Regra    SUBSTANCIA = SEMAGLUTIDA (a CMED cadastra todas as marcas pela substancia). Nao entra liraglutida
         nem tirzepatida: sao outras moleculas.
"""
import os, re
import numpy as np, pandas as pd
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))  # _paths.py fica em scripts/
from _paths import cmed_xlsx, P, RAW

TXT = ['SUBSTÂNCIA', 'CNPJ', 'LABORATÓRIO', 'CÓDIGO GGREM', 'REGISTRO', 'EAN 1', 'EAN 2', 'EAN 3', 'PRODUTO', 'APRESENTAÇÃO',
       'CLASSE TERAPÊUTICA', 'TIPO DE PRODUTO (STATUS DO PRODUTO)', 'REGIME DE PREÇO', 'RESTRIÇÃO HOSPITALAR', 'CAP',
       'CONFAZ 87', 'ICMS 0%', 'TARJA', 'COMERCIALIZAÇÃO 2025', 'DESTINAÇÃO COMERCIAL']
x = cmed_xlsx(); print('CMED:', x)
o = pd.read_excel(x, sheet_name='Planilha1', skiprows=41, converters={k: str for k in TXT})
o.columns = [str(c).strip() for c in o.columns]
num = lambda s: pd.to_numeric(s.astype(str).str.strip().str.replace('.', '', regex=False).str.replace(',', '.', regex=False), errors='coerce')

s = o[o['SUBSTÂNCIA'].str.contains('SEMAGLUTIDA', case=False, na=False)].copy()
# conferencia: algum produto de nome conhecido fora da substancia?
fora = o[o['PRODUTO'].str.contains('OZEMPIC|WEGOVY|RYBELSUS|SEMAGLUT', case=False, na=False) &
         ~o.index.isin(s.index)]
assert fora.empty, f'produto com nome de semaglutida fora da substancia: {fora.PRODUTO.unique()}'

def atributos(ap):
    a = ap.upper()
    oral = bool(re.search(r'\bCOM\b.*\b(OR|REV)\b|\bCOM OR\b', a)) and 'SOL INJ' not in a
    m = re.search(r'^\s*([\d,\.]+)\s*MG/ML', a)
    conc = float(m.group(1).replace(',', '.')) if m else np.nan                  # mg/mL (injetavel)
    m = re.search(r'\bX\s*([\d,\.]+)\s*ML', a)
    ml = float(m.group(1).replace(',', '.')) if m else np.nan                    # mL por caneta
    m = re.search(r'^\s*([\d,\.]+)\s*MG\s+COM', a)
    mg_cp = float(m.group(1).replace(',', '.')) if m else np.nan                 # mg por comprimido (oral)
    m = re.search(r'\bCT\s*(?:X\s*)?(\d+)\s*CAR', a)
    n_car = int(m.group(1)) if m else (1 if 'CAR' in a else np.nan)              # canetas por caixa
    m = re.search(r'\bX\s*(\d+)\s*$', a.strip())
    n_cp = int(m.group(1)) if (m and oral) else np.nan                           # comprimidos por caixa
    if oral:
        mg_total = mg_cp * n_cp
    else:
        mg_total = conc * ml * n_car if not np.isnan(conc * ml * n_car) else np.nan
    return pd.Series({'VIA': 'oral' if oral else 'injetavel', 'CONC_MG_ML': conc, 'ML_CANETA': ml, 'CANETAS_CAIXA': n_car,
                      'MG_COMPRIMIDO': mg_cp, 'COMPRIMIDOS_CAIXA': n_cp, 'MG_TOTAL_CAIXA': mg_total})

s = pd.concat([s, s['APRESENTAÇÃO'].apply(atributos)], axis=1)
base = ['SUBSTÂNCIA', 'PRODUTO', 'APRESENTAÇÃO', 'LABORATÓRIO', 'CNPJ', 'CÓDIGO GGREM', 'REGISTRO', 'CLASSE TERAPÊUTICA',
        'TIPO DE PRODUTO (STATUS DO PRODUTO)', 'REGIME DE PREÇO', 'RESTRIÇÃO HOSPITALAR', 'TARJA', 'COMERCIALIZAÇÃO 2025',
        'DESTINAÇÃO COMERCIAL', 'CAP', 'CONFAZ 87', 'ICMS 0%', 'VIA', 'CONC_MG_ML', 'ML_CANETA', 'CANETAS_CAIXA',
        'MG_COMPRIMIDO', 'COMPRIMIDOS_CAIXA', 'MG_TOTAL_CAIXA']
linhas = []
for _, r in s.iterrows():
    for k in ('EAN 1', 'EAN 2', 'EAN 3'):
        e = str(r[k]).strip()
        if re.fullmatch(r'\d{8,14}', e):
            d = {c: r.get(c, '') for c in base}
            d.update(EAN=e.zfill(13) if len(e) < 13 else e, CAMPO_EAN=k,
                     PF_18=num(pd.Series([r['PF 18 %']]))[0], PMC_18=num(pd.Series([r['PMC 18 %']]))[0],
                     PF_0=num(pd.Series([r['PF 0%']]))[0], PMC_0=num(pd.Series([r['PMC 0 %']]))[0],
                     FONTE='CMED 09/09/2026')
            linhas.append(d)
d = pd.DataFrame(linhas)

# EAN extras (curadoria manual), se houver
ex = os.path.join(RAW, 'curadoria', 'eans_extra.csv')
if os.path.exists(ex):
    e = pd.read_csv(ex, dtype=str, encoding='utf-8-sig').fillna('')
    e = e[~e.EAN.isin(d.EAN)]
    e = e.rename(columns={'APRESENTACAO': 'APRESENTAÇÃO', 'LABORATORIO': 'LABORATÓRIO'}).assign(FONTE='curadoria (fora da CMED)')
    d = pd.concat([d, e], ignore_index=True)

d = d.drop_duplicates('EAN').rename(columns={'SUBSTÂNCIA': 'SUBSTANCIA', 'APRESENTAÇÃO': 'APRESENTACAO', 'LABORATÓRIO': 'LABORATORIO',
      'CÓDIGO GGREM': 'GGREM', 'CLASSE TERAPÊUTICA': 'CLASSE_TERAPEUTICA', 'TIPO DE PRODUTO (STATUS DO PRODUTO)': 'TIPO_DE_PRODUTO',
      'REGIME DE PREÇO': 'REGIME_PRECO', 'RESTRIÇÃO HOSPITALAR': 'RESTRICAO_HOSPITALAR', 'COMERCIALIZAÇÃO 2025': 'COMERCIALIZACAO_2025',
      'DESTINAÇÃO COMERCIAL': 'DESTINACAO_COMERCIAL'})
d['PMC_MAX_REF'] = d['PMC_18']        # teto legal por embalagem (ICMS 18%), usado na checagem do preco coletado
d['PMC_POR_MG'] = (d.PMC_18 / d.MG_TOTAL_CAIXA).round(4)
for c in ('MG_TOTAL_CAIXA', 'CONC_MG_ML', 'ML_CANETA'):
    d[c] = pd.to_numeric(d[c], errors='coerce').round(3)
# prioridade da coleta: marcas de referencia do Novo Nordisk primeiro, depois as demais
ordem = {'OZEMPIC': 0, 'WEGOVY': 1, 'RYBELSUS': 2}
d['_o'] = d.PRODUTO.map(ordem).fillna(9)
d = d.sort_values(['_o', 'PRODUTO', 'MG_TOTAL_CAIXA', 'EAN']).drop(columns='_o').reset_index(drop=True)
d.insert(0, 'PRIORIDADE', range(1, len(d) + 1))
d.to_csv(P('eans_semaglutida.csv'), index=False, encoding='utf-8-sig')

marcas = sorted(set(d.PRODUTO.dropna().str.strip().str.lower()))
termos = ['semaglutida'] + marcas
pd.DataFrame({'TERMO': dict.fromkeys(termos).keys()}).to_csv(P('termos_busca.csv'), index=False, encoding='utf-8-sig')

print(f'{len(s)} apresentacoes de semaglutida na CMED | {len(d)} EAN unicos | {d.PRODUTO.nunique()} nomes comerciais | '
      f'{d.LABORATORIO.nunique()} laboratorios')
print(d.groupby(['PRODUTO', 'VIA', 'TIPO_DE_PRODUTO']).EAN.nunique().to_string())
