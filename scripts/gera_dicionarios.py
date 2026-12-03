# -*- coding: utf-8 -*-
"""Gera database/metadata/dicionarios/<tabela>.csv + dicionarios/_indice.csv a partir das tabelas reais.
Tipo, preenchimento e exemplo vem dos dados; a DESCRICAO vem do mapa abaixo. Falha se alguma coluna ficar sem descricao
(assim o dicionario nunca fica atras do banco). Rode de novo depois de mudar uma tabela:  python3 scripts/gera_dicionarios.py"""
import os, sys, glob
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _paths import DB, SUBSTANCIA

OUTS = os.path.join(os.path.dirname(DB), 'outputs', 'estatisticas', SUBSTANCIA)
R = os.path.join(DB, 'raw', SUBSTANCIA); PR = os.path.join(DB, 'processed', SUBSTANCIA); RC = os.path.join(DB, 'raw', '_comum')
META = os.path.join(DB, 'metadata', 'dicionarios'); os.makedirs(META, exist_ok=True)

# nome do dicionario -> (camada, caminho do arquivo exemplo, separador, granularidade)
T = {
 'aliquotas_icms_uf':         ('raw/_comum', os.path.join(RC, 'aliquotas_icms_uf.csv'), ',', '1 linha por UF'),
 'bps_catmat':                ('raw', os.path.join(R, 'bps', 'bps_catmat_semaglutida.csv'), ',', '1 linha por codigo CATMAT de semaglutida'),
 'bps_precos':                ('raw', os.path.join(R, 'bps', 'bps_precos_semaglutida.tsv'), '\t', '1 linha por item de compra publica (SIASG/Compras.gov.br)'),
 'coleta_log_vtex':           ('raw', os.path.join(R, 'redes', 'vtex', 'coleta_log_DSP.csv'), ',', '1 linha por consulta (EAN ou termo) x rede; 1 arquivo por rede'),
 'coleta_log_agente':         ('raw', os.path.join(R, 'redes', 'agente', 'ARAUJO', 'coleta_log_ARAUJO.csv'), ',', '1 linha por consulta (EAN ou termo) x rede; 1 arquivo por rede'),
 'coleta_precos_agente':      ('raw', os.path.join(R, 'redes', 'agente', 'ARAUJO', 'coleta_precos_ARAUJO.csv'), ',', '1 linha por EAN (planilha de trabalho do agente)'),
 'rede_agente':               ('raw', os.path.join(R, 'redes', 'agente', 'ARAUJO', 'rede_ARAUJO.csv'), ',', '1 linha (cadastro da rede)'),
 'correcoes_precos':          ('raw', os.path.join(R, 'curadoria', 'correcoes_precos.csv'), ',', '1 linha por correcao de status (REDE x EAN)'),
 'eans_semaglutida':          ('processed', os.path.join(PR, 'eans_semaglutida.csv'), ',', '1 linha por EAN da CMED (48)'),
 'termos_busca':              ('processed', os.path.join(PR, 'termos_busca.csv'), ',', '1 linha por termo de descoberta (13)'),
 'cmed_semaglutida_aliquotas':('processed', os.path.join(PR, 'cmed_semaglutida_aliquotas.csv'), ',', '1 linha por EAN x tipo de preco (PF/PMC) x aliquota de ICMS'),
 'cmed_semaglutida_investigacao': ('processed', os.path.join(PR, 'cmed_semaglutida_investigacao.csv'), ',', '1 linha por EAN da CMED (48)'),
 'cmed_semaglutida_resumo':   ('processed', os.path.join(PR, 'cmed_semaglutida_resumo.csv'), ',', '1 linha por produto x laboratorio x via'),
 'precos_redes_semaglutida_log': ('processed', os.path.join(PR, 'precos_redes_semaglutida_log.csv'), ',', '1 linha por linha dos logs (auditoria, sem deduplicar)'),
 'precos_redes_semaglutida':  ('processed', os.path.join(PR, 'precos_redes_semaglutida.csv'), ',', '1 linha por EAN x rede (consulta mais valida)'),
 'eans_fora_da_cmed':         ('processed', os.path.join(PR, 'eans_fora_da_cmed.csv'), ',', '1 linha por rede x EAN achado na busca por termo que nao esta na CMED'),
 'cobertura_redes':           ('processed', os.path.join(PR, 'cobertura_redes.csv'), ',', '1 linha por rede'),
 'bps_limpo':                 ('processed', os.path.join(PR, 'bps_limpo.csv'), ',', '1 linha por item de compra do BPS, com flags de qualidade'),
 'bps_resumo':                ('processed', os.path.join(PR, 'bps_resumo.csv'), ',', '1 linha por grupo de compra (via x concentracao x volume)'),
 'bps_resumo_marca':          ('processed', os.path.join(PR, 'bps_resumo_marca.csv'), ',', '1 linha por marca base x via'),
 'estat_obs_ean_grupo':       ('outputs/estatisticas', os.path.join(OUTS, 'estat_obs_ean_grupo.csv'), ',', '1 linha por EAN x grupo empresarial (mediana das redes do grupo); base de todas as estatisticas'),
 'estat_precos_por_ean':      ('outputs/estatisticas', os.path.join(OUTS, 'estat_precos_por_ean.csv'), ',', '1 linha por EAN com preco no varejo (25): distribuicao entre grupos e comparacao com o governo'),
 'estat_por_produto':         ('outputs/estatisticas', os.path.join(OUTS, 'estat_por_produto.csv'), ',', '1 linha por produto (9)'),
 'estat_por_rede':            ('outputs/estatisticas', os.path.join(OUTS, 'estat_por_rede.csv'), ',', '1 linha por grupo empresarial (6)'),
 'bps_x_cmed_por_ean':        ('processed', os.path.join(PR, 'bps_x_cmed_por_ean.csv'), ',', '1 linha por EAN da CMED (48), com o que o setor publico pagou pelo grupo'),
}

G = {  # descricao por nome de coluna (vale para todas as tabelas, salvo override em O)
 # --- identificacao / CMED ---
 'EAN': 'Codigo de barras (GTIN) da apresentacao, como texto de 13 digitos. Chave de ligacao entre CMED, redes e BPS (o BPS nao tem EAN).',
 'PRIORIDADE': 'Ordem de coleta: 1 = Ozempic, Wegovy e Rybelsus (referencias); numeros maiores = marcas mais novas.',
 'SUBSTANCIA': 'Principio ativo na lista CMED (aqui, SEMAGLUTIDA).',
 'PRODUTO': 'Nome comercial em maiusculas (CMED).',
 'APRESENTACAO': 'Texto da apresentacao na CMED (concentracao, volume, caneta/comprimidos).',
 'LABORATORIO': 'Laboratorio titular do registro (CMED).',
 'CNPJ': 'CNPJ do laboratorio (CMED).',
 'GGREM': 'Codigo GGREM da apresentacao (CMED, "CODIGO GGREM").',
 'REGISTRO': 'Numero de registro na Anvisa.',
 'CLASSE_TERAPEUTICA': 'Classe terapeutica (CMED).',
 'TIPO_DE_PRODUTO': 'Tipo na CMED (Biologico, Novo, Similar, Generico etc.).',
 'REGIME_PRECO': 'Regime de preco na CMED.',
 'RESTRICAO_HOSPITALAR': 'Restricao hospitalar (Sim/Nao) na CMED.',
 'TARJA': 'Tarja do medicamento (CMED).',
 'COMERCIALIZACAO_2025': 'Campo "comercializacao 2025" da CMED (Sim/Nao).',
 'DESTINACAO_COMERCIAL': 'Destinacao comercial na CMED.',
 'CAP': 'Sujeito ao CAP (desconto minimo obrigatorio nas vendas ao governo). Nenhum EAN de semaglutida e: nao ha PMVG.',
 'CONFAZ 87': 'Isencao de ICMS pelo Convenio 87 (Sim/Nao). Nenhum EAN de semaglutida tem.',
 'ICMS 0%': 'Produto na lista de ICMS 0% (Sim/Nao). Nenhum EAN de semaglutida tem.',
 'VIA': 'Via de administracao: injetavel (caneta) ou oral (comprimido).',
 'CONC_MG_ML': 'Concentracao da solucao injetavel, mg/mL (0,68; 1,34; 2,27; 3,2). Vazio para oral.',
 'ML_CANETA': 'Volume da caneta, mL (1,5 ou 3). Vazio para oral.',
 'CANETAS_CAIXA': 'Numero de canetas na embalagem.',
 'MG_COMPRIMIDO': 'Dose do comprimido, mg (3, 7 ou 14). Vazio para injetavel.',
 'COMPRIMIDOS_CAIXA': 'Numero de comprimidos na embalagem.',
 'MG_TOTAL_CAIXA': 'Miligramas totais de semaglutida na embalagem (denominador do preco por mg).',
 'CAMPO_EAN': 'Em qual dos campos EAN 1/2/3 da CMED o codigo apareceu.',
 'PF_18': 'Preco de Fabrica CMED com ICMS de 18%, R$ (teto de venda ao governo; sem PMVG, e o teto publico).',
 'PMC_18': 'Preco Maximo ao Consumidor CMED com ICMS de 18%, R$.',
 'PF_0': 'Preco de Fabrica CMED na aliquota 0%, R$.',
 'PMC_0': 'PMC CMED na aliquota 0%, R$.',
 'FONTE': 'Fonte e data da lista CMED usada (xlsx de conformidade, carga 09/09/2026).',
 'PMC_MAX_REF': 'PMC de referencia do EAN (CMED, ICMS 18%), R$. Base de RAZAO_PMC.',
 'PMC_POR_MG': 'PMC_18 / MG_TOTAL_CAIXA, R$ por mg.',
 'PF_POR_MG': 'PF_18 / MG_TOTAL_CAIXA, R$ por mg.',
 'EAN_EM_N_GGREM': 'Em quantos codigos GGREM distintos a lista CMED inteira usa este EAN (esperado: 1).',
 'EAN_REPETIDO_OUTRO_PRODUTO': 'True se o EAN aparece em produto de outra substancia na lista CMED (esperado: False).',
 'PMC_MIN_UF': 'Menor PMC entre as aliquotas de ICMS da lista, R$.',
 'PMC_MAX_UF': 'Maior PMC entre as aliquotas de ICMS da lista, R$.',
 'PMVG': 'PMVG = PF_18 x (1 - CAP 21,55%), so se CAP = Sim. Vazio em todos os EAN de semaglutida.',
 'PMC_REF': 'PMC de referencia da mesma via/concentracao/volume (menor PMC_18 entre Ozempic/Wegovy/Rybelsus), R$. Em tabelas do BPS: PMC CMED do produto de referencia do grupo.',
 'INDICE_VS_REF': 'PMC_18 / PMC_REF. 1 = igual ao produto de referencia; 0,5 = metade.',
 'EH_REFERENCIA': 'True para as marcas do Novo Nordisk usadas como referencia (Ozempic, Wegovy, Rybelsus, Poviztra, Extensior).',
 'COMERCIALIZADO_2025': 'True se COMERCIALIZACAO_2025 = Sim. Em cmed_semaglutida_resumo: True se algum EAN do produto foi comercializado.',
 'N_EAN': 'Numero de EAN do produto.',
 'PMC_MIN': 'Menor PMC_18 do produto, R$.', 'PMC_MAX': 'Maior PMC_18 do produto, R$.',
 'PMC_MG_MIN': 'Menor PMC por mg do produto, R$/mg.', 'PMC_MG_MAX': 'Maior PMC por mg do produto, R$/mg.',
 'INDICE_VS_REF_MED': 'Mediana de INDICE_VS_REF do produto.',
 'TERMO': 'Termo de busca por descoberta (semaglutida ou nome comercial). Nos logs: termo usado quando BUSCA = TERMO; vazio quando BUSCA = EAN.',
 'ALIQUOTA': 'Aliquota de ICMS da coluna de preco da CMED (0%, 12%, 17%, 17,5%, 18%... 23%).',
 'TIPO': 'Tipo de preco da CMED: PF (fabrica) ou PMC (consumidor).',
 'VALOR': 'Preco em R$ (cmed_semaglutida_aliquotas) ou valor total da compra, QUANTIDADE x PRECO_UNITARIO, R$ (bps_limpo).',
 # --- redes ---
 'REDE': 'Codigo da rede: RAIA, DROGASIL, PANVEL, ARAUJO, PAGUEMENOS, EXTRAFARMA, DSP, PACHECO, SAOJOAO.',
 'REDE_ID': 'Codigo da rede (mesmo dominio de REDE; renomeado para REDE na ingestao).',
 'GRUPO_EMPRESARIAL': 'Grupo dono da rede. Redes do mesmo grupo repetem catalogo/preco: contar por grupo (RD Saude = Raia+Drogasil; Pague Menos = Pague Menos+Extrafarma; DPSP = DSP+Pacheco).',
 'STATUS': 'Resultado da consulta: ok, nao_encontrado, indisponivel (sem estoque; vale se ha preco de vitrine), exige_cep, bloqueado, duvida. Na tabela consolidada ja considera a curadoria.',
 'STATUS_ORIGINAL': 'STATUS do log antes da correcao de curadoria (preenchido so quando houve correcao).',
 'CORRECAO': 'Motivo da correcao de curadoria (raw/<subst>/curadoria/correcoes_precos.csv); vazio se nao houve.',
 'STATUS_CORRIGIDO': 'Novo STATUS que substitui o do log.',
 'MOTIVO': 'Justificativa da correcao de status.',
 'PRECO': 'Preco de vitrine, R$, sem login/CPF (sem desconto de laboratorio). Vazio se nao ha preco. Em bps_*: ver PRECO_UNITARIO.',
 'PRECO_DE': 'Preco "de" (cheio, riscado) mostrado no site, R$. Igual a PRECO quando nao ha desconto. Usado tambem para inferir a aliquota implicita.',
 'URL': 'Pagina do produto na rede.',
 'DATA': 'Data e hora da consulta (horario local).',
 'EAN_CONFIRMADO': 'O site confirmou o EAN consultado (sim/nao).',
 'EAN_SITE': 'EAN que o site mostra para o produto achado.',
 'PRODUTO_SITE': 'Nome do produto como aparece no site.',
 'OBS': 'Observacao livre da coleta (ex.: "2 sellers; PRECO e o do seller padrao").',
 'ARQUIVO': 'Arquivo de log de origem da linha.',
 'BUSCA': 'Tipo de consulta: EAN (busca pelo codigo) ou TERMO (descoberta por palavra).',
 'NA_LISTA_CMED': 'sim/nao: o EAN achado esta entre os 48 EAN da CMED (recalculado na ingestao).',
 'SITE': 'URL base do site da rede.',
 'DISPONIVEL': 'sim/nao: ha estoque no catalogo. Preco sem estoque (nao) e preco antigo e nao entra como valido.',
 'SELLER': 'Vendedor do preco (marketplace). Quando ha varios, vale o seller padrao.',
 'PRECO_MIN_SELLERS': 'Menor preco entre os sellers com estoque, R$ (VTEX).',
 'RAZAO_PMC': 'PRECO / PMC_MAX_REF (PMC a 18%).',
 'ALIQUOTA_IMPLICITA': 'Aliquota de ICMS que a rede cobra, inferida pelo preco (ou PRECO_DE) do Ozempic/Wegovy contra o PMC da CMED (tolerancia R$ 0,05). Reflete a UF do IP do visitante.',
 'PMC_UF': 'PMC da CMED na ALIQUOTA_IMPLICITA da rede, R$.',
 'RAZAO_PMC_UF': 'PRECO / PMC_UF. 1,000 = no teto; produtos e marcas tem fator proprio, igual entre redes.',
 'DESCONTO_SITE': '1 - PRECO/PRECO_DE (so para preco valido). Desconto comercial visivel no site.',
 'PRECO_VALIDO': 'True se STATUS e ok/indisponivel, ha PRECO e DISPONIVEL <> nao. So estas linhas entram nas estatisticas.',
 'PRECO_POR_MG': 'PRECO / MG_TOTAL_CAIXA, R$ por mg.',
 'ALERTA': 'Alerta automatico: "acima do PMC da UF" (razao > 1,005) ou "abaixo de 35% do PMC". Limpo quando ha correcao de curadoria.',
 'EAN_CONSULTADOS': 'EAN consultados na rede (48).',
 'LINHAS_BLOQUEIO_ERRO': 'Linhas de log com bloqueio ou erro.',
 'TERMOS_DESCOBERTA': 'Linhas de log da busca por termo.',
 'MODO': 'Como a rede foi coletada: vtex (JS no console, API publica) ou agente (agente do Claude no Chrome).',
 'ok': 'Numero de EAN com status ok.', 'indisponivel': 'Numero de EAN indisponiveis.', 'duvida': 'Numero de EAN em duvida.',
 'exige_cep': 'Numero de EAN que exigiram CEP.', 'nao_encontrado': 'Numero de EAN nao encontrados.',
 'CLASSIFICACAO': 'possivel semaglutida (conferir) ou outro produto/acessorio (agulha, seringa, suplemento, liraglutida...).',
 'BUSCA_SUGERIDA': 'Texto sugerido para a busca no site.',
 'PRECO_ARAUJO': 'Preco no site (coluna de trabalho do agente; sufixo = rede).', 'PRECO_DE_ARAUJO': 'Preco "de" no site (coluna de trabalho).',
 'STATUS_ARAUJO': 'Status da consulta (coluna de trabalho).', 'URL_ARAUJO': 'URL do produto (coluna de trabalho).', 'DATA_ARAUJO': 'Data da consulta (coluna de trabalho).',
 # --- BPS ---
 'ITEM': 'Numero do item na compra.', 'CATMAT': 'Codigo CATMAT do material (7 de semaglutida; ver bps_catmat).',
 'DATA_COMPRA': 'Data da compra.', 'QUANTIDADE': 'Quantidade comprada (unidades de fornecimento). Em bps_resumo*: soma no grupo.',
 'PRECO_UNITARIO': 'Preco por unidade de fornecimento, R$: por caneta (injetavel, TBTE) ou por comprimido (oral).',
 'UNID_FORNEC': 'Unidade de fornecimento (TBTE = caneta/tubete; COMPR = comprimido).', 'CAPACIDADE_UNID': 'Capacidade da unidade, mL (quando informada).',
 'UNID_MEDIDA': 'Unidade de medida da capacidade.', 'UASG': 'Codigo da unidade compradora.', 'NOME_UASG': 'Nome da unidade compradora.',
 'UF': 'UF da unidade compradora.', 'ESFERA': 'Esfera (federal/estadual/municipal).', 'MODALIDADE': 'Modalidade de compra.', 'FORMA': 'Forma de compra.',
 'FORNECEDOR': 'Fornecedor vencedor.', 'MARCA': 'Marca informada na compra (texto livre).', 'ID_COMPRA': 'Identificador da compra.',
 'DESCRICAO_DETALHADA': 'Descricao do item (texto livre).', 'DESCRICAO': 'Descricao do codigo CATMAT.', 'PDM': 'Padrao descritivo de material do CATMAT.',
 'ANO': 'Ano da compra.', 'ML_INFERIDO': 'True se ML_CANETA foi inferido pela concentracao (0,68 -> 1,5; 2,27 e 3,2 -> 3 mL).',
 'MARCA_NORM': 'Marca normalizada a partir de MARCA + descricao; "(EMS, provavel)" etc. quando so o fabricante e conhecido; vazio se nao identificada.',
 'PF_REF': 'PF CMED (ICMS 18%) do produto de referencia do grupo, R$ (por caneta ou por comprimido).',
 'VOLUME_FORA_DA_CMED': 'True se o volume da caneta nao existe na CMED para a concentracao (usa-se o PF da concentracao).',
 'ALIQ_UF': 'Aliquota interna de ICMS da UF compradora (fracao).', 'PF_UF': 'PF ajustado ao ICMS da UF: PF_REF x 0,82 / (1 - ALIQ_UF), R$.',
 'RAZAO_PF': 'PRECO_UNITARIO / PF_REF.', 'RAZAO_PF_UF': 'PRECO_UNITARIO / PF_UF. Acima de 1 = pagou acima do teto do PF.',
 'UNID_INCOMPATIVEL': 'Flag: unidade nao bate com a via (injetavel fora de TBTE; oral em COMPR com preco > R$ 100).',
 'CATMAT_INCONSISTENTE': 'Flag: CATMAT oral com caneta ou marca injetavel.', 'ERRO_ESCALA': 'Flag: preco < 5% ou > 5x o PF_UF (erro de digitacao/unidade).',
 'VALIDA': 'True se nenhuma flag de erro e preco > 0.', 'GRUPO': 'Grupo comparavel: via x concentracao x volume (por caneta) ou dose (por comprimido).',
 'OUTLIER': 'Flag: fora de Q1-1,5 IQR / Q3+1,5 IQR dentro do GRUPO (regra da NT 13/2025-DESID; grupos com >= 5 compras).',
 'USO_ESTATISTICA': 'True se VALIDA e nao OUTLIER: entra nos resumos.',
 'N_COMPRAS': 'Numero de compras.', 'N_ORGAOS': 'Numero de unidades compradoras (UASG).', 'N_UF': 'Numero de UF compradoras.',
 'MIN': 'Menor preco unitario, R$.', 'P25': 'Percentil 25 do preco unitario, R$.', 'MEDIANA': 'Mediana do preco unitario, R$.',
 'P75': 'Percentil 75 do preco unitario, R$.', 'MAX': 'Maior preco unitario, R$.', 'MEDIA_POND': 'Media ponderada pela quantidade, R$.',
 'VALOR_TOTAL': 'Soma de QUANTIDADE x PRECO_UNITARIO, R$.', 'RAZAO_PF_MEDIANA': 'MEDIANA / PF_REF.', 'RAZAO_PF_POND': 'MEDIA_POND / PF_REF.',
 'RAZAO_PF_UF_MEDIANA': 'Mediana de RAZAO_PF_UF (cada compra contra o PF da sua UF).', 'PCT_COMPRAS_ACIMA_PF': 'Fracao das compras acima do PF da UF.',
 'N_ACIMA_PF': 'Numero de compras acima do PF da UF.', 'ULTIMA_COMPRA': 'Data da compra mais recente.', 'MARCA_BASE': 'Primeira palavra de MARCA_NORM.',
 'BPS_N_COMPRAS': 'Compras do grupo do EAN no BPS (so as usadas na estatistica).', 'BPS_N_ORGAOS': 'Unidades compradoras do grupo.', 'BPS_QUANTIDADE': 'Quantidade comprada no grupo.',
 'BPS_MIN': 'Menor preco unitario do grupo.', 'BPS_P25': 'P25 do grupo.', 'BPS_MEDIANA': 'Mediana do preco unitario do grupo (R$ por caneta/comprimido).',
 'BPS_P75': 'P75 do grupo.', 'BPS_MAX': 'Maior preco do grupo.', 'BPS_MEDIA_POND': 'Media ponderada do grupo.', 'BPS_ULTIMA_COMPRA': 'Ultima compra do grupo.',
 'BPS_MEDIANA_POR_EMBALAGEM': 'BPS_MEDIANA x unidades da embalagem CMED (canetas ou comprimidos/caixa), R$: comparavel ao PF_18 do EAN.',
 'RAZAO_BPS_PF': 'BPS_MEDIANA_POR_EMBALAGEM / PF_18 do EAN.', 'TEM_COMPRA_NO_BPS': 'True se o grupo do EAN tem compras no BPS (a ligacao e por grupo, nao por EAN).',
 'BPS_N_MARCA': 'Compras do grupo cuja marca normalizada e o produto do EAN.', 'BPS_MEDIANA_MARCA': 'Mediana do preco unitario dessas compras.',
 # --- estatisticas (06_estatisticas.py) ---
 'ROTULO': 'Produto + apresentacao, legivel (ex.: Ozempic 1,34 mg/mL x 1,5 mL).',
 'R_PF': 'Preco do varejo / PF da UF do grupo (mesmo teto do governo).', 'R_PMC': 'Preco do varejo / PMC da UF do grupo (elimina a diferenca de ICMS).',
 'N_REDES': 'Numero de redes do grupo com preco valido.', 'REDES': 'Redes do grupo usadas (separadas por +).',
 'UNID_EMB': 'Unidades por embalagem (canetas ou comprimidos), usadas para levar o preco do BPS a embalagem.',
 'N_GRUPOS': 'Numero de grupos empresariais com preco valido para o EAN.',
 'PRECO_MIN': 'Menor preco entre grupos, R$ por embalagem.', 'PRECO_MEDIANA': 'Mediana entre grupos, R$ por embalagem.', 'PRECO_MAX': 'Maior preco entre grupos, R$ por embalagem.',
 'R_PMC_MIN': 'Menor preco / PMC da UF.', 'R_PMC_MEDIANA': 'Mediana de preco / PMC da UF.', 'R_PMC_MAX': 'Maior preco / PMC da UF.',
 'R_PF_MIN': 'Menor preco / PF da UF.', 'R_PF_MEDIANA': 'Mediana de preco / PF da UF.', 'R_PF_MAX': 'Maior preco / PF da UF.',
 'AMPLITUDE_R$_PCT': 'Maior / menor preco em R$ - 1 (fracao).', 'AMPLITUDE_AJUST_ICMS_PCT': 'Maior / menor R_PMC - 1 (fracao): amplitude sem o efeito do ICMS.',
 'GRUPO_MAIS_BARATO': 'Grupo empresarial com o menor preco do EAN.', 'GRUPO_MAIS_CARO': 'Grupo empresarial com o maior preco do EAN.',
 'GOV_BASE': 'Base da comparacao com o governo: marca (>= 3 compras da marca), grupo (todas as marcas; indicativa) ou vazio (sem comparacao).',
 'GOV_N': 'Compras do governo na base usada.', 'GOV_QTD': 'Quantidade comprada nessas compras.', 'GOV_UF': 'UF distintas nessas compras.',
 'GOV_MEDIANA_EMB': 'Mediana paga pelo governo, R$ por embalagem.', 'GOV_P25_EMB': 'P25 pago pelo governo, R$ por embalagem.', 'GOV_P75_EMB': 'P75 pago pelo governo, R$ por embalagem.',
 'GOV_R_PF_MEDIANA': 'Mediana de preco pago / PF da UF da compra.', 'GOV_R_PF_P25': 'P25 de preco pago / PF.', 'GOV_R_PF_P75': 'P75 de preco pago / PF.',
 'GOV_PCT_ACIMA_PF': 'Fracao das compras do governo acima do PF da UF.', 'GOV_PRIMEIRA_COMPRA': 'Data da compra mais antiga na base.', 'GOV_ULTIMA_COMPRA': 'Data da compra mais recente na base.',
 'RAZAO_GOV_VAREJO': 'GOV_MEDIANA_EMB / PRECO_MEDIANA do varejo.', 'DIF_R$_GOV_VAREJO': 'GOV_MEDIANA_EMB - PRECO_MEDIANA, R$.',
 'PF_MEDIANA_VAREJO_X_GOV_PP': 'R_PF_MEDIANA do varejo - GOV_R_PF_MEDIANA, em pontos percentuais.',
 'N_EAN_COM_PRECO': 'EAN do produto (ou do grupo) com preco valido no varejo.', 'N_OBS_EAN_GRUPO': 'Observacoes EAN x grupo empresarial do produto.',
 'R_PMC_P25': 'P25 de preco / PMC.', 'R_PMC_P75': 'P75 de preco / PMC.', 'R_PF_MEDIANA_VAREJO': 'Mediana de preco / PF no varejo.',
 'GOV_N_COMPRAS_MARCA': 'Compras do governo identificadas pela marca do produto.', 'GOV_R_PF_MEDIANA_MARCA': 'Mediana de preco / PF dessas compras.',
 'GOV_PCT_ACIMA_PF_MARCA': 'Fracao dessas compras acima do PF.', 'RAZAO_GOV_VAREJO_MEDIANA': 'Mediana de RAZAO_GOV_VAREJO entre os EAN do produto.',
 'N_EAN_COM_GOVERNO': 'EAN do produto com comparacao com o governo.',
 'N_EAN_MENOR_PRECO_R$': 'EAN em que o grupo tem o menor preco em R$.', 'N_EAN_MENOR_PCT_PMC': 'EAN em que o grupo tem o menor preco em % do PMC.',
 'DESCONTO_SITE_MEDIANO': 'Mediana do desconto de vitrine (preco "de" x preco "por"); vazio se a rede nao exibe preco "de".',
 'SIGLA_UF': 'Sigla da UF.', 'ALIQUOTA_ICMS': 'Aliquota interna de ICMS da UF (texto, ex.: 18%).',
}
O = {  # overrides (tabela, coluna)
 ('coleta_log_agente', 'STATUS'): 'Resultado da consulta: ok, nao_encontrado, indisponivel, exige_cep, bloqueado, duvida (decidido pelo agente).',
 ('coleta_log_vtex', 'STATUS'): 'Resultado da consulta: ok (EAN achado com estoque), indisponivel (achado sem estoque), nao_encontrado, duvida, bloqueado.',
 ('coleta_log_vtex', 'REDE'): 'Codigo da rede.', ('coleta_log_vtex', 'TERMO'): 'Termo de busca quando BUSCA = TERMO; vazio quando BUSCA = EAN.',
 ('eans_fora_da_cmed', 'TERMO'): 'Termo de busca que trouxe o produto.', ('eans_fora_da_cmed', 'PRECO'): 'Preco de vitrine, R$.',
 ('cobertura_redes', 'REDE'): 'Codigo da rede.',
 ('bps_x_cmed_por_ean', 'PRODUTO'): 'Nome comercial em maiusculas (CMED).',
 ('estat_por_rede', 'REDES'): 'Redes do grupo empresarial (separadas por +).',
 ('aliquotas_icms_uf', 'UF'): 'Sigla da UF.',
}

falt = []; idx = []
for nome, (camada, f, sep, gran) in T.items():
    if not os.path.exists(f):
        print('AVISO arquivo ausente', f); continue
    d = pd.read_csv(f, sep=sep, dtype=str, encoding='utf-8-sig')
    d = d.replace('', pd.NA)
    linhas = []
    for c in d.columns:
        desc = O.get((nome, c)) or G.get(c)
        if not desc: falt.append((nome, c)); desc = ''
        num = pd.to_numeric(d[c].dropna().str.replace(',', '.'), errors='coerce')
        tipo = 'booleano' if set(d[c].dropna().unique()) <= {'True', 'False'} and d[c].notna().any() else \
               ('numerico' if len(num) and num.notna().all() and not d[c].dropna().str.fullmatch(r'0\d+').any() and c not in ('EAN', 'GGREM', 'CNPJ', 'REGISTRO', 'UASG', 'CATMAT', 'ID_COMPRA', 'EAN_SITE') else 'texto')
        ex = d[c].dropna().iloc[0] if d[c].notna().any() else ''
        linhas.append({'COLUNA': c, 'TIPO': tipo, 'PREENCHIDO_PCT': round(100 * d[c].notna().mean()), 'EXEMPLO': str(ex)[:60], 'DESCRICAO': desc})
    pd.DataFrame(linhas).to_csv(os.path.join(META, nome + '.csv'), index=False, encoding='utf-8-sig')
    idx.append({'TABELA': nome, 'CAMADA': camada, 'ARQUIVO_EXEMPLO': os.path.relpath(f, DB), 'GRANULARIDADE': gran, 'LINHAS_EXEMPLO': len(d), 'COLUNAS': len(d.columns)})
pd.DataFrame(idx).to_csv(os.path.join(META, '_indice.csv'), index=False, encoding='utf-8-sig')
if falt:
    print('SEM DESCRICAO:', falt); sys.exit(1)
print(len(idx), 'dicionarios em', META)
