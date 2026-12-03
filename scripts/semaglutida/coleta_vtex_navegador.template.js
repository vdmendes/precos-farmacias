/* Coleta de precos de SEMAGLUTIDA nas redes com loja VTEX (API publica de catalogo). Roda no CONSOLE do Chrome.
 *
 * COMO USAR (detalhes em COLETA_NAVEGADOR.md):
 *   1. Abra o site da rede (ex.: https://www.paguemenos.com.br) numa JANELA ANONIMA, sem login e sem CEP.
 *   2. F12 > Console. Se o Chrome pedir, digite:  allow pasting   (Enter).
 *   3. Cole o arquivo inteiro e tecle Enter. Nao feche a aba: leva ~2-3 min por rede (48 EAN + descoberta).
 *   4. Ao final baixa  coleta_log_<REDE>.csv  -> salve em  database/raw/semaglutida/redes/vtex/
 *
 * Duas buscas por rede:
 *   BUSCA=EAN    cada EAN da CMED:  /api/catalog_system/pub/products/search?fq=alternateIds_Ean:<EAN>
 *   BUSCA=TERMO  texto livre ("semaglutida", "ozempic", ...): acha EAN que NAO estao na lista (NA_LISTA_CMED=nao)
 * E o mesmo preco que o visitante anonimo ve ("por" = Price; "de" = ListPrice). Sem login, sem CEP, sem CPF.
 * credentials:'omit' => nao envia cookies: uma aba normal da o mesmo preco anonimo da janela anonima.
 * PRECO vazio quando a VTEX devolve 0 (sem estoque). DISPONIVEL = sim/nao (AvailableQuantity nao e estoque real).
 * PRECO = seller padrao; PRECO_MIN_SELLERS = menor preco entre os sellers com estoque (marketplace).
 * O mesmo EAN pode repetir em varios termos: 03_ingere_coleta.py deduplica por EAN x REDE.
 * Captcha/bloqueio (403, 429, HTML no lugar de JSON): para na hora e baixa o que ja foi coletado.
 * Gerado por 02_pacotes_chrome.py a partir de database/processed/semaglutida/eans_semaglutida.csv — NAO edite a lista aqui.
 */
(async () => {
  const DADOS = /*__DADOS__*/ null;
  const HOSTS = /*__HOSTS__*/ null;           // hostname -> REDE_ID
  const PAUSA_MS = 1200, PAGINA = 50, MAX_PAGINAS = 6;
  const rede = HOSTS[location.hostname];
  if (!rede) { console.error('Abra o site de uma das redes VTEX (' + Object.keys(HOSTS).join(', ') + ') e rode de novo.'); return; }
  const site = location.origin, naLista = new Set(DADOS.eans.map(e => e.EAN));
  const dorme = ms => new Promise(r => setTimeout(r, ms));
  const agora = () => { const d = new Date(), p = n => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`; };
  const COLS = ['SITE', 'EAN', 'STATUS', 'EAN_SITE', 'PRODUTO_SITE', 'PRECO', 'PRECO_DE', 'DISPONIVEL', 'URL', 'DATA', 'REDE', 'OBS',
                'BUSCA', 'TERMO', 'NA_LISTA_CMED', 'SELLER', 'PRECO_MIN_SELLERS'];
  const linhas = [];
  const add = o => { linhas.push(Object.assign(Object.fromEntries(COLS.map(c => [c, ''])), { SITE: site, DATA: agora(), REDE: rede }, o)); };
  const csv = () => [COLS.join(',')].concat(linhas.map(l => COLS.map(c => {
      const v = String(l[c] ?? ''); return /[",\n;]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }).join(','))).join('\n');
  const baixa = () => { const b = new Blob(['﻿' + csv()], { type: 'text/csv;charset=utf-8' }), a = document.createElement('a');
    a.href = URL.createObjectURL(b); a.download = `coleta_log_${rede}.csv`; document.body.appendChild(a); a.click(); a.remove();
    window.__sema_csv = csv(); console.log(`${linhas.length} linhas. Se o download nao abriu: copy(window.__sema_csv)`); };

  class Bloqueio extends Error {}
  let fase = 'EAN';                      // fase atual, para rotular o bloqueio
  async function api(path) {
    const r = await fetch(site + path, { headers: { Accept: 'application/json' }, credentials: 'omit' });
    const t = await r.text();
    if (r.status === 403 || r.status === 429) throw new Bloqueio('HTTP ' + r.status);
    if (r.status === 404) return [];
    let js;
    try { js = JSON.parse(t); }
    catch (e) {                           // so aqui se procura captcha: a resposta nao e JSON
      if (!t.trim() && (r.status === 200 || r.status === 206)) return [];
      throw new Bloqueio('resposta nao e JSON (provavel captcha/bloqueio), HTTP ' + r.status);
    }
    if (!r.ok && r.status !== 206) throw new Error('HTTP ' + r.status);
    return js;
  }
  const pos = x => (typeof x === 'number' && x > 0) ? x : '';          // VTEX devolve 0 quando nao ha estoque
  const oferta = it => { const ss = it.sellers || [], s = ss.find(x => x.sellerDefault) || ss[0] || {};
    const ps = ss.map(x => x.commertialOffer || {}).filter(o => (o.AvailableQuantity || 0) > 0 && o.Price > 0).map(o => o.Price);
    return { of: s.commertialOffer || {}, seller: s.sellerName || s.sellerId || '', nSellers: ss.length, min: ps.length ? Math.min(...ps) : '' }; };
  function registra(p, it, extra) {
    const { of, seller, nSellers, min } = oferta(it), q = of.AvailableQuantity || 0, preco = pos(of.Price);
    // AvailableQuantity nao e estoque real (muitas lojas usam teto fixo): so se guarda sim/nao
    const status = q > 0 ? (preco === '' ? 'duvida' : 'ok') : 'indisponivel';
    add(Object.assign({ EAN: it.ean, STATUS: status, EAN_SITE: it.ean, PRODUTO_SITE: p.productName,
      PRECO: preco, PRECO_DE: pos(of.ListPrice), DISPONIVEL: q > 0 ? 'sim' : 'nao', URL: p.link || '', SELLER: seller,
      PRECO_MIN_SELLERS: min, NA_LISTA_CMED: naLista.has(String(it.ean)) ? 'sim' : 'nao' }, extra,
      { OBS: [extra.OBS, nSellers > 1 ? `${nSellers} sellers; PRECO e o do seller padrao` : '', status === 'duvida' ? 'disponivel mas sem preco' : ''].filter(Boolean).join('; ') }));
  }
  console.log(`[${rede}] ${DADOS.eans.length} EAN + ${DADOS.termos.length} termos. Nao feche a aba.`);
  try {
    for (const [i, e] of DADOS.eans.entries()) {                       // 1) por EAN
      const js = await api('/api/catalog_system/pub/products/search?fq=alternateIds_Ean:' + e.EAN);
      let achou = false;
      for (const p of js) for (const it of (p.items || [])) if (String(it.ean || '').trim() === e.EAN) {
        registra(p, it, { BUSCA: 'EAN', OBS: 'EAN confirmado na API' }); achou = true; }
      if (!achou) add({ EAN: e.EAN, STATUS: 'nao_encontrado', BUSCA: 'EAN', NA_LISTA_CMED: 'sim', OBS: 'busca por EAN sem resultado' });
      if ((i + 1) % 10 === 0) console.log(`  EAN ${i + 1}/${DADOS.eans.length}`);
      await dorme(PAUSA_MS);
    }
    const vistos = new Set(); fase = 'TERMO';                          // 2) por termo (descoberta)
    for (const termo of DADOS.termos) {
      for (let pg = 0; pg < MAX_PAGINAS; pg++) {
        const js = await api(`/api/catalog_system/pub/products/search?ft=${encodeURIComponent(termo)}&_from=${pg * PAGINA}&_to=${pg * PAGINA + PAGINA - 1}`);
        for (const p of js) for (const it of (p.items || [])) {
          const k = termo + '|' + it.ean + '|' + p.productId; if (vistos.has(k)) continue; vistos.add(k);
          registra(p, it, { BUSCA: 'TERMO', TERMO: termo });
        }
        await dorme(PAUSA_MS);
        if (js.length < PAGINA) break;
      }
      console.log(`  termo "${termo}" ok`);
    }
    console.log(`[${rede}] concluido.`);
  } catch (err) {
    if (err instanceof Bloqueio) { add({ STATUS: 'bloqueado', BUSCA: fase, OBS: String(err.message) });
      console.warn(`[${rede}] BLOQUEIO: ${err.message}. Parando; baixando o parcial. Tente mais tarde, em outra aba.`); }
    else { add({ STATUS: 'erro', BUSCA: fase, OBS: String(err.message).slice(0, 150) }); console.error(err); }
  }
  baixa();
})();
