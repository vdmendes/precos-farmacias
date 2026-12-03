# -*- coding: utf-8 -*-
"""06 - Estatisticas: distribuicao dos precos por medicamento entre as redes e comparacao com o governo (BPS).

Entrada  database/processed/<subst>/{eans_semaglutida, precos_redes_semaglutida, cmed_semaglutida_aliquotas,
                                      bps_limpo, bps_x_cmed_por_ean}.csv
Saida    outputs/estatisticas/<subst>/
           estat_obs_ean_grupo.csv       1 linha por EAN x grupo empresarial (preco de vitrine, % do PF e do PMC)
           estat_precos_por_ean.csv      1 linha por EAN com preco online: dispersao entre redes e comparacao com o governo
           estat_por_produto.csv         1 linha por medicamento (nome comercial)
           estat_por_rede.csv            1 linha por grupo empresarial
           fig1_escada_por_ean.png       cada EAN: redes (pontos) x governo (mediana e quartis), em % do PF
           fig2_distribuicao_produto.png % do PMC nas redes e % do PF no governo, por medicamento
           fig3_varejo_vs_governo.png    R$ por embalagem: mediana das redes x mediana do governo
           fig4_dispersao_entre_redes.png amplitude do preco entre as redes, por EAN

Unidades de comparacao
  * Redes: preco de vitrine por embalagem (sem login). Redes do mesmo grupo empresarial viram UMA observacao (mediana do grupo).
  * % do PF  = preco / PF da CMED na aliquota de ICMS da UF (redes: aliquota implicita; governo: UF compradora). Mesmo teto para os dois lados.
  * % do PMC = preco da rede / PMC da CMED na aliquota implicita (retira a diferenca de ICMS entre redes).
  * Governo: compras do BPS usadas na estatistica (sem erros e sem outliers). Base 'marca' quando ha >= 3 compras da marca no grupo;
    base 'grupo' (todas as marcas) so quando o PF do EAN e o da referencia do grupo; senao, sem comparacao.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from _paths import P, OUT_STATS
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt

os.makedirs(OUT_STATS, exist_ok=True)
S = lambda n: os.path.join(OUT_STATS, n)
rd = lambda n, **k: pd.read_csv(P(n), encoding='utf-8-sig', **k)

eans = rd('eans_semaglutida.csv', dtype={'EAN': str})
pr = rd('precos_redes_semaglutida.csv', dtype={'EAN': str})
al = rd('cmed_semaglutida_aliquotas.csv', dtype={'EAN': str})
bps = rd('bps_limpo.csv')
xe = rd('bps_x_cmed_por_ean.csv', dtype={'EAN': str})

# ---------- rotulos ----------
def num(x):
    return float(str(x).replace(',', '.'))
def fmt(x):
    return ('%g' % x).replace('.', ',')
def rotulo(r):
    nome = r.PRODUTO.capitalize()
    if r.VIA == 'oral':
        return '%s %s mg x%d' % (nome, fmt(r.MG_COMPRIMIDO), int(r.COMPRIMIDOS_CAIXA))
    s = '%s %s mg/mL x %s mL' % (nome, fmt(r.CONC_MG_ML), fmt(r.ML_CANETA))
    return s + (' (2 canetas)' if r.CANETAS_CAIXA == 2 else '')
eans['ROTULO'] = eans.apply(rotulo, axis=1)
eans['UNID_EMB'] = np.where(eans.VIA.eq('oral'), eans.COMPRIMIDOS_CAIXA, eans.CANETAS_CAIXA)

# ---------- varejo: observacoes EAN x grupo empresarial ----------
pf = al[al.TIPO.eq('PF')].set_index(['EAN', 'ALIQUOTA']).VALOR
v = pr[pr.PRECO_VALIDO.astype(str).eq('True') & pr.PRECO.gt(0)].copy()
v['PF_REDE'] = [pf.get((e, a), np.nan) for e, a in zip(v.EAN, v.ALIQUOTA_IMPLICITA)]
v['R_PF'] = v.PRECO / v.PF_REDE
obs = v.groupby(['EAN', 'GRUPO_EMPRESARIAL']).agg(PRECO=('PRECO', 'median'), R_PF=('R_PF', 'median'), R_PMC=('RAZAO_PMC_UF', 'median'),
                                                  N_REDES=('REDE', 'nunique'), REDES=('REDE', lambda s: '+'.join(sorted(s.unique())))).reset_index()
obs = obs.merge(eans[['EAN', 'PRODUTO', 'ROTULO']], on='EAN')
obs.round(4).to_csv(S('estat_obs_ean_grupo.csv'), index=False, encoding='utf-8-sig')

# ---------- governo: compras do BPS por EAN ----------
u = bps[bps.USO_ESTATISTICA.astype(str).eq('True')].copy()
u['MARCA_BASE'] = u.MARCA_NORM.fillna('').str.split(' ').str[0]
gov_rows, gov_ratios = [], {}
for _, e in eans.merge(xe[['EAN', 'GRUPO']], on='EAN').iterrows():
    sub = u[u.GRUPO.eq(e.GRUPO)]
    marca = sub[sub.MARCA_BASE.eq(e.PRODUTO)]
    pf_ref = sub.PF_REF.iloc[0] if len(sub) else np.nan
    un = e.UNID_EMB
    pf_un = e.PF_18 / un                                  # PF (ICMS 18%) por unidade (caneta ou comprimido)
    if len(marca) >= 3:
        base, s = 'marca', marca
    elif len(sub) and abs(e.PF_18 / un - pf_ref) < 0.01:
        base, s = 'grupo', sub
    else:
        base, s = '', sub.iloc[0:0]
    if len(s):
        pf_uf = pf_un * 0.82 / (1 - s.ALIQ_UF)             # PF do EAN no ICMS da UF compradora, por unidade
        r = (s.PRECO_UNITARIO / pf_uf)
        gov_ratios[e.EAN] = r          # Series indexada pela compra (para nao contar 2x a mesma compra em EAN do mesmo grupo)
        gov_rows.append({'EAN': e.EAN, 'GOV_BASE': base, 'GOV_N': len(s), 'GOV_QTD': s.QUANTIDADE.sum(), 'GOV_UF': s.UF.nunique(),
                         'GOV_MEDIANA_EMB': s.PRECO_UNITARIO.median() * un, 'GOV_P25_EMB': s.PRECO_UNITARIO.quantile(.25) * un,
                         'GOV_P75_EMB': s.PRECO_UNITARIO.quantile(.75) * un, 'GOV_R_PF_MEDIANA': r.median(),
                         'GOV_R_PF_P25': r.quantile(.25), 'GOV_R_PF_P75': r.quantile(.75), 'GOV_PCT_ACIMA_PF': (r > 1.0005).mean(),
                         'GOV_PRIMEIRA_COMPRA': pd.to_datetime(s.DATA_COMPRA).min().date().isoformat(), 'GOV_ULTIMA_COMPRA': pd.to_datetime(s.DATA_COMPRA).max().date().isoformat()})
gov = pd.DataFrame(gov_rows)

# ---------- tabela por EAN ----------
g = obs.groupby('EAN')
e1 = g.agg(N_GRUPOS=('GRUPO_EMPRESARIAL', 'nunique'), PRECO_MIN=('PRECO', 'min'), PRECO_MEDIANA=('PRECO', 'median'), PRECO_MAX=('PRECO', 'max'),
           R_PMC_MIN=('R_PMC', 'min'), R_PMC_MEDIANA=('R_PMC', 'median'), R_PMC_MAX=('R_PMC', 'max'),
           R_PF_MIN=('R_PF', 'min'), R_PF_MEDIANA=('R_PF', 'median'), R_PF_MAX=('R_PF', 'max')).reset_index()
e1['AMPLITUDE_R$_PCT'] = (e1.PRECO_MAX / e1.PRECO_MIN - 1)
e1['AMPLITUDE_AJUST_ICMS_PCT'] = (e1.R_PMC_MAX / e1.R_PMC_MIN - 1)
idx = obs.loc[obs.groupby('EAN').PRECO.idxmin()].set_index('EAN').GRUPO_EMPRESARIAL; e1['GRUPO_MAIS_BARATO'] = e1.EAN.map(idx)
idx = obs.loc[obs.groupby('EAN').PRECO.idxmax()].set_index('EAN').GRUPO_EMPRESARIAL; e1['GRUPO_MAIS_CARO'] = e1.EAN.map(idx)
e1 = eans[['PRIORIDADE', 'EAN', 'PRODUTO', 'ROTULO', 'VIA', 'UNID_EMB', 'PF_18', 'PMC_18']].merge(e1, on='EAN').merge(gov, on='EAN', how='left')
e1['RAZAO_GOV_VAREJO'] = e1.GOV_MEDIANA_EMB / e1.PRECO_MEDIANA
e1['DIF_R$_GOV_VAREJO'] = e1.GOV_MEDIANA_EMB - e1.PRECO_MEDIANA
e1['PF_MEDIANA_VAREJO_X_GOV_PP'] = (e1.R_PF_MEDIANA - e1.GOV_R_PF_MEDIANA) * 100
e1 = e1.sort_values('PRIORIDADE').reset_index(drop=True)
e1.round(4).to_csv(S('estat_precos_por_ean.csv'), index=False, encoding='utf-8-sig')

# ---------- por produto ----------
q = lambda p: (lambda s: s.quantile(p))
rows = []
for prod, o in obs.groupby('PRODUTO'):
    lst = [gov_ratios[e] for e in e1[(e1.PRODUTO == prod) & (e1.GOV_BASE == 'marca')].EAN if e in gov_ratios]
    gr = pd.concat(lst) if lst else pd.Series(dtype=float); gr = gr[~gr.index.duplicated()].values
    gv = e1[e1.PRODUTO == prod]
    rows.append({'PRODUTO': prod, 'N_EAN_COM_PRECO': o.EAN.nunique(), 'N_OBS_EAN_GRUPO': len(o),
                 'R_PMC_MIN': o.R_PMC.min(), 'R_PMC_P25': o.R_PMC.quantile(.25), 'R_PMC_MEDIANA': o.R_PMC.median(), 'R_PMC_P75': o.R_PMC.quantile(.75), 'R_PMC_MAX': o.R_PMC.max(),
                 'R_PF_MEDIANA_VAREJO': o.R_PF.median(),
                 'GOV_N_COMPRAS_MARCA': len(gr), 'GOV_R_PF_MEDIANA_MARCA': np.median(gr) if len(gr) else np.nan,
                 'GOV_PCT_ACIMA_PF_MARCA': (gr > 1.0005).mean() if len(gr) else np.nan,
                 'RAZAO_GOV_VAREJO_MEDIANA': gv.RAZAO_GOV_VAREJO.median(), 'N_EAN_COM_GOVERNO': int(gv.GOV_N.notna().sum())})
prod = pd.DataFrame(rows).sort_values('R_PMC_MEDIANA', ascending=False)
prod.round(4).to_csv(S('estat_por_produto.csv'), index=False, encoding='utf-8-sig')

# ---------- por grupo empresarial ----------
menor_rs = obs.merge(e1[['EAN', 'PRECO_MIN']], on='EAN'); menor_rs = menor_rs[np.isclose(menor_rs.PRECO, menor_rs.PRECO_MIN, rtol=0.001)]
menor_pm = obs.merge(e1[['EAN', 'R_PMC_MIN']], on='EAN'); menor_pm = menor_pm[np.isclose(menor_pm.R_PMC, menor_pm.R_PMC_MIN, atol=0.0015)]
desc = v.assign(D=1 - v.PRECO / v.PRECO_DE).groupby('GRUPO_EMPRESARIAL').D.median()
rr = obs.groupby('GRUPO_EMPRESARIAL').agg(REDES=('REDES', lambda s: '+'.join(sorted(set('+'.join(s).split('+'))))), N_EAN_COM_PRECO=('EAN', 'nunique'),
                                           R_PMC_MEDIANA=('R_PMC', 'median'), R_PF_MEDIANA=('R_PF', 'median')).reset_index()
rr['N_EAN_MENOR_PRECO_R$'] = rr.GRUPO_EMPRESARIAL.map(menor_rs.groupby('GRUPO_EMPRESARIAL').EAN.nunique()).fillna(0).astype(int)
rr['N_EAN_MENOR_PCT_PMC'] = rr.GRUPO_EMPRESARIAL.map(menor_pm.groupby('GRUPO_EMPRESARIAL').EAN.nunique()).fillna(0).astype(int)
rr['DESCONTO_SITE_MEDIANO'] = rr.GRUPO_EMPRESARIAL.map(desc)
aliq = pr.groupby('GRUPO_EMPRESARIAL').ALIQUOTA_IMPLICITA.first(); rr['ALIQUOTA_IMPLICITA'] = rr.GRUPO_EMPRESARIAL.map(aliq)
rr = rr.sort_values('R_PMC_MEDIANA')
rr.round(4).to_csv(S('estat_por_rede.csv'), index=False, encoding='utf-8-sig')

# ---------- numeros-chave (para o relatorio) ----------
todo_gov = pd.concat([gov_ratios[e] for e in e1[e1.GOV_BASE.eq('marca')].EAN]); todo_gov = todo_gov[~todo_gov.index.duplicated()].values
print('EAN com preco online: %d | observacoes EAN x grupo: %d | grupos: %d' % (obs.EAN.nunique(), len(obs), obs.GRUPO_EMPRESARIAL.nunique()))
print('Varejo: mediana %% do PF %.3f | mediana %% do PMC %.3f' % (obs.R_PF.median(), obs.R_PMC.median()))
print('Governo (base marca): %d compras | mediana %% do PF %.3f | acima do PF %.1f%%' % (len(todo_gov), np.median(todo_gov), 100 * (todo_gov > 1.0005).mean()))
print('EAN com comparacao: %d (marca %d, grupo %d)' % (e1.GOV_N.notna().sum(), e1.GOV_BASE.eq('marca').sum(), e1.GOV_BASE.eq('grupo').sum()))
c = e1.dropna(subset=['RAZAO_GOV_VAREJO'])
cm = c[c.GOV_BASE.eq('marca')]
print('Comparacao por MARCA (%d EAN): governo/varejo mediana %.3f | min %.3f | max %.3f | governo paga menos em %d' % (len(cm), cm.RAZAO_GOV_VAREJO.median(), cm.RAZAO_GOV_VAREJO.min(), cm.RAZAO_GOV_VAREJO.max(), (cm.RAZAO_GOV_VAREJO < 1).sum()))
print('Governo/varejo (R$ por embalagem): mediana %.3f | min %.3f | max %.3f | governo paga menos em %d de %d EAN' %
      (c.RAZAO_GOV_VAREJO.median(), c.RAZAO_GOV_VAREJO.min(), c.RAZAO_GOV_VAREJO.max(), (c.RAZAO_GOV_VAREJO < 1).sum(), len(c)))
print('Amplitude entre redes (R$): mediana %.1f%% | max %.1f%% | ajustada ao ICMS: mediana %.1f%% | max %.1f%%' %
      (100 * e1['AMPLITUDE_R$_PCT'].median(), 100 * e1['AMPLITUDE_R$_PCT'].max(), 100 * e1.AMPLITUDE_AJUST_ICMS_PCT.median(), 100 * e1.AMPLITUDE_AJUST_ICMS_PCT.max()))

# ---------- figuras ----------
AZ, LJ, CZ, VD = '#1f5f99', '#d9822b', '#6b6b6b', '#2e8b57'
plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.alpha': .25, 'figure.dpi': 130})

# fig1: escada
d = e1.copy(); n = len(d)
fig, ax = plt.subplots(figsize=(9.2, 0.33 * n + 2.4))
for i, r in d[::-1].reset_index(drop=True).iterrows():
    o = obs[obs.EAN == r.EAN]
    ax.scatter(o.R_PF, [i] * len(o), s=26, color=AZ, alpha=.8, zorder=3, label='Redes (1 ponto por grupo empresarial)' if i == 0 else None)
    if pd.notna(r.GOV_N):
        ax.plot([r.GOV_R_PF_P25, r.GOV_R_PF_P75], [i, i], color=LJ, lw=4, alpha=.5, solid_capstyle='butt', zorder=2,
                label='Governo: quartis das compras' if i == 0 or not any(pd.notna(d[::-1].reset_index(drop=True).GOV_N[:i])) else None)
        ax.scatter([r.GOV_R_PF_MEDIANA], [i], marker='D', s=34, facecolor=LJ if r.GOV_BASE == 'marca' else 'white', edgecolor=LJ, linewidth=1.2, zorder=4)
ax.scatter([], [], marker='D', color=LJ, label='Governo: mediana, compras da marca (BPS)')
ax.scatter([], [], marker='D', facecolor='white', edgecolor=LJ, label='Governo: mediana, grupo de apresentacao (todas as marcas)')
ax.axvline(1, color='#a33', lw=1.2, ls='--'); ax.text(1.005, n - .2, 'PF = teto de venda ao governo', color='#a33', fontsize=8, va='bottom')
ax.set_yticks(range(n)); ax.set_yticklabels(d.ROTULO[::-1], fontsize=8)
ax.set_xlabel('Preço como proporção do PF da CMED (no ICMS da UF)'); ax.set_ylim(-.7, n + .6)
ax.legend(loc='upper center', bbox_to_anchor=(0.42, -0.07), ncol=2, fontsize=8, frameon=False)
ax.set_title('Preço por apresentação: redes de farmácia x compras públicas', loc='left', fontsize=11)
fig.tight_layout(); fig.savefig(S('fig1_escada_por_ean.png')); plt.close(fig)

# fig2: distribuicao por medicamento
ordem = list(prod.PRODUTO)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 4.6), gridspec_kw={'width_ratios': [1.35, 1]})
bp = a1.boxplot([obs[obs.PRODUTO == p].R_PMC.values for p in ordem], vert=False, widths=.55, patch_artist=True, showfliers=False,
                medianprops=dict(color='k'), boxprops=dict(facecolor='#cfe0f0', edgecolor=AZ), whiskerprops=dict(color=AZ), capprops=dict(color=AZ))
for i, p in enumerate(ordem):
    y = obs[obs.PRODUTO == p].R_PMC.values
    a1.scatter(y, np.random.default_rng(1).normal(i + 1, .06, len(y)), s=9, color=AZ, alpha=.55, zorder=3)
a1.set_yticks(range(1, len(ordem) + 1)); a1.set_yticklabels([p.capitalize() + ' (%d)' % obs[obs.PRODUTO == p].EAN.nunique() for p in ordem])
a1.axvline(1, color='#a33', ls='--', lw=1); a1.set_xlabel('Preço da rede / PMC da CMED (ICMS da rede)'); a1.set_title('Redes: % do PMC', loc='left')
a1.invert_yaxis()
gp = [p for p in ordem if len(prod.set_index('PRODUTO').loc[p].GOV_N_COMPRAS_MARCA.__class__ is float and [] or [1]) and prod.set_index('PRODUTO').loc[p].GOV_N_COMPRAS_MARCA > 0]
gdat = [pd.concat([gov_ratios[e] for e in e1[(e1.PRODUTO == p) & (e1.GOV_BASE == 'marca')].EAN]) for p in gp]
gdat = [x[~x.index.duplicated()].values for x in gdat]
if gdat:
    a2.boxplot(gdat, vert=False, widths=.55, patch_artist=True, showfliers=False, medianprops=dict(color='k'),
               boxprops=dict(facecolor='#f6dcc0', edgecolor=LJ), whiskerprops=dict(color=LJ), capprops=dict(color=LJ))
    a2.set_yticks(range(1, len(gp) + 1)); a2.set_yticklabels(['%s (%d compras)' % (p.capitalize(), len(x)) for p, x in zip(gp, gdat)])
a2.axvline(1, color='#a33', ls='--', lw=1); a2.set_xlabel('Preço pago / PF da CMED (ICMS da UF compradora)'); a2.set_title('Governo (BPS): % do PF', loc='left'); a2.invert_yaxis()
fig.suptitle('Distribuição do preço por medicamento', x=.01, ha='left', fontsize=11); fig.tight_layout(); fig.savefig(S('fig2_distribuicao_produto.png')); plt.close(fig)

# fig3: varejo x governo (R$ por embalagem)
fig, ax = plt.subplots(figsize=(6.4, 5.4))
cores = dict(zip(sorted(c.PRODUTO.unique()), plt.cm.tab10.colors))
for p, o in c.groupby('PRODUTO'):
    ax.scatter(o.PRECO_MEDIANA, o.GOV_MEDIANA_EMB, s=46, facecolor=[cores[p] if b == 'marca' else 'white' for b in o.GOV_BASE], edgecolor=cores[p], linewidth=1.4, zorder=3)
    ax.scatter([], [], s=46, color=cores[p], label=p.capitalize())
lim = [min(c.PRECO_MEDIANA.min(), c.GOV_MEDIANA_EMB.min()) * .8, max(c.PRECO_MEDIANA.max(), c.GOV_MEDIANA_EMB.max()) * 1.2]
ax.plot(lim, lim, color=CZ, lw=1, ls='--'); ax.text(lim[1] * .55, lim[1] * .62, 'governo = varejo', color=CZ, rotation=35, fontsize=8)
ax.set_xscale('log'); ax.set_yscale('log'); ax.set_xlim(lim); ax.set_ylim(lim)
ax.set_xlabel('Mediana das redes, R$ por embalagem'); ax.set_ylabel('Mediana das compras públicas, R$ por embalagem')
ax.legend(fontsize=8, ncol=2, loc='upper left', title='cheio = compras da marca; vazado = grupo', title_fontsize=7); ax.set_title('Governo x varejo, por EAN', loc='left', fontsize=11)
fig.tight_layout(); fig.savefig(S('fig3_varejo_vs_governo.png')); plt.close(fig)

# fig4: dispersao entre redes
d4 = e1.sort_values('AMPLITUDE_R$_PCT', ascending=True).reset_index(drop=True)
fig, ax = plt.subplots(figsize=(8, 0.28 * len(d4) + 1.6)); y = np.arange(len(d4))
ax.barh(y + .2, 100 * d4['AMPLITUDE_R$_PCT'], height=.38, color=AZ, label='Em R$ (inclui diferença de ICMS)')
ax.barh(y - .2, 100 * d4.AMPLITUDE_AJUST_ICMS_PCT, height=.38, color=VD, label='Em % do PMC (sem ICMS)')
ax.set_yticks(y); ax.set_yticklabels(d4.ROTULO, fontsize=8); ax.set_xlabel('Preço mais alto / mais baixo entre os grupos de redes, menos 1 (%)')
ax.legend(fontsize=8, loc='lower right'); ax.set_title('Dispersão do preço entre as redes', loc='left', fontsize=11)
fig.tight_layout(); fig.savefig(S('fig4_dispersao_entre_redes.png')); plt.close(fig)
print('estatisticas em', OUT_STATS)
