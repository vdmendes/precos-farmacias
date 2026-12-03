# -*- coding: utf-8 -*-
"""Caminhos do projeto precos-farmacias. Os scripts rodam de qualquer pasta.

Organizacao: o projeto e multi-farmaco. Cada etapa da base tem uma subpasta por substancia:
  database/raw/<substancia>/        fontes sem mexer (logs das redes, BPS, curadoria)
  database/raw/_comum/              fontes compartilhadas entre substancias (ex.: aliquotas de ICMS por UF)
  database/processed/<substancia>/  gerado pelos scripts
  outputs/{apresentacao,relatorios,estatisticas}/<substancia>/
A substancia vem da variavel de ambiente SUBSTANCIA (padrao: semaglutida)."""
import os
SUBSTANCIA = os.environ.get('SUBSTANCIA', 'semaglutida')
BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
DB = os.path.join(BASE, 'database')
RAW_COMUM = os.path.join(DB, 'raw', '_comum')
RAW = os.path.join(DB, 'raw', SUBSTANCIA); PROC = os.path.join(DB, 'processed', SUBSTANCIA); META = os.path.join(DB, 'metadata')
OUT = os.path.join(BASE, 'outputs')
OUT_APRES = os.path.join(OUT, 'apresentacao', SUBSTANCIA); OUT_REL = os.path.join(OUT, 'relatorios', SUBSTANCIA); OUT_STATS = os.path.join(OUT, 'estatisticas', SUBSTANCIA)
P = lambda n: os.path.join(PROC, n)

# Lista oficial CMED (xlsx "conformidade", carga 09/09/2026). Nao e copiada para ca (12 MB).
# Ordem de busca: variavel CMED_XLSX; database/raw/_comum/cmed/*.xlsx; PFPB-orcamento-pessoal (SSD); copia antiga.
_DESID = os.path.abspath(os.path.join(BASE, '..'))
_CANDIDATOS = [
    os.path.join(_DESID, 'PFPB-orcamento-pessoal', 'dados', 'dados-SAMMED', 'raw', 'cmed_lista_oficial_20260909'),
    os.path.join(_DESID, 'PFPB-orcamento-pessoal_antigo_20261016', 'dados', 'dados-SAMMED', 'raw', 'cmed_lista_oficial_20260909'),
    os.path.join(RAW_COMUM, 'cmed'),
]
def cmed_xlsx():
    if os.environ.get('CMED_XLSX'):
        return os.environ['CMED_XLSX']
    for d in _CANDIDATOS:
        if os.path.isdir(d):
            xs = sorted(f for f in os.listdir(d) if f.lower().endswith('.xlsx'))
            if xs:
                return os.path.join(d, xs[-1])
    raise SystemExit('Lista CMED nao encontrada. Defina CMED_XLSX=/caminho/xls_conformidade_site_*.xlsx '
                     'ou salve o xlsx em database/raw/_comum/cmed/.')

# Redes (as mesmas de PFPB-orcamento-pessoal/dados/dados-preco-scrap/redes.csv). 'vtex' = API publica de catalogo.
REDES = {
    'PAGUEMENOS': ('Pague Menos',        'https://www.paguemenos.com.br',        'vtex'),
    'EXTRAFARMA': ('Extrafarma',         'https://www.extrafarma.com.br',        'vtex'),
    'DSP':        ('Drogaria Sao Paulo', 'https://www.drogariasaopaulo.com.br',  'vtex'),
    'PACHECO':    ('Drogarias Pacheco',  'https://www.drogariaspacheco.com.br',  'vtex'),
    'SAOJOAO':    ('Farmacias Sao Joao', 'https://www.saojoaofarmacias.com.br',  'vtex'),
    'RAIA':       ('Droga Raia',         'https://www.drogaraia.com.br',         'agente'),
    'DROGASIL':   ('Drogasil',           'https://www.drogasil.com.br',          'agente'),
    'PANVEL':     ('Panvel',             'https://www.panvel.com',            'agente'),
    'ARAUJO':     ('Drogaria Araujo',    'https://www.araujo.com.br',            'agente'),
}

# Grupo empresarial: redes do mesmo grupo repetem catalogo e preco; contar por GRUPO evita inflar a amostra
GRUPOS = {'RAIA': 'RD Saude', 'DROGASIL': 'RD Saude', 'PAGUEMENOS': 'Pague Menos', 'EXTRAFARMA': 'Pague Menos',
          'DSP': 'DPSP', 'PACHECO': 'DPSP', 'SAOJOAO': 'Sao Joao', 'PANVEL': 'Panvel', 'ARAUJO': 'Araujo'}
