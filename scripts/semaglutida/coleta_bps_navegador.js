/* Compras publicas de SEMAGLUTIDA — Banco de Precos em Saude / Compras.gov.br (API Pesquisa de Preco). Console do Chrome.
 *
 * COMO USAR (COLETA_NAVEGADOR.md, parte 3):
 *   1. Abra  https://dadosabertos.compras.gov.br  (mesma origem da API; sem login).
 *   2. F12 > Console; se pedir, digite  allow pasting ; cole este arquivo inteiro e Enter.
 *   3. Baixa 2 arquivos:  bps_catmat_semaglutida.csv (itens do catalogo achados)  e
 *      bps_precos_semaglutida.tsv (compra a compra, mesmo layout de farmanguinhos-planta). Salve em database/raw/semaglutida/bps/.
 * Metodo (o mesmo de farmanguinhos-planta/scripts/coleta_navegador.md):
 *   a) catalogo: PDMs da classe 6505 (medicamentos) cujo nome/descricao tem "semaglutida" -> itens CATMAT;
 *      os CATMAT ja conhecidos (611249, 462141, 611245, 611246) entram sempre
 *   b) precos: 1_consultarMaterial?tipo=codigoItemCatalogo&codigo=<catmat>, de 2024-01-01 ate hoje, 500 por pagina
 * O BPS/SIASG NAO tem EAN: o vinculo com a lista de EAN e feito depois por CATMAT + concentracao + marca (05_*.py).
 */
(async () => {
  const BASE = 'https://dadosabertos.compras.gov.br', INI = '2024-01-01';
  const CONHECIDOS = [611249, 462141, 611245, 611246];
  const FIM = new Date().toISOString().slice(0, 10), dorme = ms => new Promise(r => setTimeout(r, ms));
  if (location.origin !== BASE) { console.error('Abra ' + BASE + ' e rode de novo.'); return; }
  async function pega(path, tent = 3) {
    for (let i = 0; i < tent; i++) {
      try { const r = await fetch(BASE + path, { headers: { Accept: 'application/json' } });
        if (r.status === 429) { await dorme(4000 * (i + 1)); continue; }
        if (!r.ok) throw new Error('HTTP ' + r.status + ' ' + path);
        return await r.json(); } catch (e) { if (i === tent - 1) throw e; await dorme(1500); }
    }
  }
  async function todas(path) {             // percorre as paginas ate acabar
    let pg = 1, out = [];
    for (;;) {
      const j = await pega(path + (path.includes('?') ? '&' : '?') + `pagina=${pg}&tamanhoPagina=500`);
      const res = (j && (j.resultado || j.data || [])) || []; out = out.concat(res);
      const tot = (j && (j.totalPaginas || 1)) || 1;
      if (pg >= tot || !res.length) break; pg++; await dorme(400);
    }
    return out;
  }
  const esc = v => { v = String(v ?? '').replace(/\t|\r|\n/g, ' '); return v; };
  const baixa = (nome, txt, tipo) => { const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + txt], { type: tipo })); a.download = nome; document.body.appendChild(a); a.click(); a.remove(); };
  const ehSema = o => /semaglutid|ozempic|wegovy|rybelsus|poviztra|extensior/i.test(JSON.stringify(o));

  console.log('1/3 catalogo (PDM da classe 6505)...');
  const pdms = await todas('/modulo-material/3_consultarPdmMaterial?codigoClasse=6505');
  const pdmSema = pdms.filter(ehSema).map(p => p.codigoPdm ?? p.codigo_pdm).filter(Boolean);
  console.log('   PDMs com semaglutida:', pdmSema.join(', ') || '(nenhum pelo nome; so os CATMAT conhecidos)');
  let itens = [];
  for (const pdm of pdmSema) { itens = itens.concat((await todas(`/modulo-material/4_consultarItemMaterial?codigoPdm=${pdm}`))); await dorme(300); }
  const catmat = new Set(CONHECIDOS);
  itens.filter(ehSema).forEach(i => catmat.add(Number(i.codigoItem ?? i.codigo_item)));
  const cat = ['CATMAT,DESCRICAO,PDM'].concat(itens.filter(ehSema).map(i =>
    [i.codigoItem ?? i.codigo_item, '"' + esc(i.descricaoItem ?? i.descricao_item).replace(/"/g, '""') + '"', i.codigoPdm ?? i.codigo_pdm].join(',')));
  baixa('bps_catmat_semaglutida.csv', cat.join('\n'), 'text/csv;charset=utf-8');
  console.log('   CATMAT a consultar:', [...catmat].join(', '));

  console.log('2/3 precos por CATMAT...');
  const H = ['ITEM', 'CATMAT', 'DATA_COMPRA', 'QUANTIDADE', 'PRECO_UNITARIO', 'UNID_FORNEC', 'CAPACIDADE_UNID', 'UNID_MEDIDA', 'UASG', 'NOME_UASG',
             'UF', 'ESFERA', 'MODALIDADE', 'FORMA', 'FORNECEDOR', 'MARCA', 'ID_COMPRA', 'DESCRICAO_DETALHADA'];
  const linhas = [H.join('\t')]; let n = 0;
  for (const c of catmat) {
    const rs = await todas(`/modulo-pesquisa-preco/1_consultarMaterial?tipo=codigoItemCatalogo&codigo=${c}&dataCompraInicio=${INI}&dataCompraFim=${FIM}`);
    for (const r of rs) {
      linhas.push([1, c, (r.dataCompra || '').slice(0, 10), r.quantidade, r.precoUnitario, r.siglaUnidadeFornecimento, r.capacidadeUnidadeFornecimento,
        r.siglaUnidadeMedida, r.codigoUasg, r.nomeUasg, r.estado, r.esfera, r.modalidade, r.forma, r.nomeFornecedor, r.marca, r.idCompra,
        r.descricaoDetalhadaItem].map(esc).join('\t')); n++;
    }
    console.log(`   CATMAT ${c}: ${rs.length} compras`); await dorme(400);
  }
  console.log('3/3 baixando...', n, 'compras');
  baixa('bps_precos_semaglutida.tsv', linhas.join('\n'), 'text/tab-separated-values;charset=utf-8');
})();
