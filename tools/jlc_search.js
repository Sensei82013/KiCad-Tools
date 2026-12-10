// JLCPCB parts search from the browser, for filling BOM lines with LCSC numbers (KICAD_SKILLS.md §9).
//
// How: open https://jlcpcb.com/parts in the built-in browser (or Claude in Chrome), then paste this whole
// file into the browser's JavaScript tool (`javascript_tool`) once. It defines three helpers on `window`:
//
//   await jq("100nF 0402 X7R", 6)          // top 6 in-stock hits: Basic first, then Preferred, then by stock
//   await jq("C1525", 1)                   // check one LCSC number (part, type, stock, 100+ price, description)
//   await jq("10nF 0402", 6, true)         // Basic / Preferred parts only
//   jrun(["C1525", "270nH 0603", ...])     // many lookups in the background, 2.5 s apart (the tool call times
//   jdone; jres.join("\n")                 //   out at ~45 s, so start it, then read jres until jdone is true)
//
// Each hit: "Cxxxx | model | base/expand[/pref] | stock | price at 100 | description". "base" = JLC Basic
// (no loading fee), "expand" = Extended (a loading fee per unique part per design), "/pref" = Preferred
// Extended (no fee on economic assembly). This is the API jlcpcb.com's own parts page calls; it needs no
// sign-in. Space the requests out (the helpers do), and don't hammer it.
//
// Checked 2026-12-06 (Chess tiles). If the endpoint moves, find the new one with read_network_requests while
// searching on the parts page.
//
// JLC's own footprints (for the CPL: KiCad/tools/jlc_fit.py). Different origin: open
// https://easyeda.com/api/products/C1525/components?version=6.4.19.5 in the browser (scripted requests to
// easyeda.com are refused), paste this file there, then:
//   eefp(["C1525", "C5378721", ...])     // background, 4 s apart, retries when rate-limited (it is, after ~20)
//   eedone; JSON.stringify(eeout)        // {LCSC: {package, pads: [[num, x, y], ...]}} mm from JLC's origin, y down
// and save that as the project's jlc_footprints.json. A part with no EasyEDA package comes back with "err":
// give it a plain footprint by hand only if it's a symmetric 2-pin part, and say so in a "note".

window.jq = async (kw, n = 6, basicOnly = false) => {
  const body = {keyword: kw, currentPage: 1, pageSize: 25, searchType: 2, presaleType: "stock"};
  const r = await fetch("/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList/v2",
    {method: "POST", headers: {"content-type": "application/json"}, credentials: "include", body: JSON.stringify(body)});
  const j = await r.json();
  let L = (j.data && j.data.componentPageInfo && j.data.componentPageInfo.list) || [];
  L = L.filter(c => c.stockCount > 0);
  const rank = c => c.componentLibraryType === "base" ? 0 : c.preferredComponentFlag ? 1 : 2;
  L.sort((a, b) => (rank(a) - rank(b)) || (b.stockCount - a.stockCount));
  if (basicOnly) L = L.filter(c => rank(c) < 2);
  const p100 = c => {
    const p = (c.componentPrices || []).find(x => x.startNumber <= 100 && (x.endNumber >= 100 || x.endNumber === -1));
    return p ? p.productPrice : null;
  };
  return L.slice(0, n).map(c => [c.componentCode, c.componentModelEn,
    c.componentLibraryType + (c.preferredComponentFlag ? "/pref" : ""), c.stockCount, p100(c),
    (c.describe || "").slice(0, 110)].join(" | "));
};

window.jrun = (queries, n = 1, delay = 2500) => {
  window.jres = []; window.jdone = false;
  (async () => {
    for (const q of queries) {
      try { const r = await jq(q, n); window.jres.push(q + " => " + (r.length ? r.join("\n      ") : "none")); }
      catch (e) { window.jres.push(q + " => ERR " + e); }
      await new Promise(s => setTimeout(s, delay));
    }
    window.jdone = true;
  })();
  return "started " + queries.length;
};

window.eefp = (codes, delay = 4000) => {
  window.eeout = {}; window.eedone = false;
  (async () => {
    for (const c of codes) {
      for (let attempt = 0; attempt < 4; attempt++) {
        try {
          const t = await (await fetch("https://easyeda.com/api/products/" + c + "/components?version=6.4.19.5")).text();
          if (t.startsWith("<")) { await new Promise(s => setTimeout(s, 10000)); continue; }     // rate-limited
          const pk = (JSON.parse(t).result || {}).packageDetail;
          if (!pk) { window.eeout[c] = {err: "no EasyEDA package"}; break; }
          const ds = pk.dataStr, ox = +ds.head.x, oy = +ds.head.y, U = 0.254;           // canvas unit = 10 mil
          window.eeout[c] = {package: pk.title, pads: (ds.shape || []).filter(s => s.startsWith("PAD~")).map(s => {
            const f = s.split("~"); return [f[8], +((+f[2] - ox) * U).toFixed(4), +((+f[3] - oy) * U).toFixed(4)]; })};
          break;
        } catch (e) { window.eeout[c] = {err: String(e)}; }
      }
      await new Promise(s => setTimeout(s, delay));
    }
    window.eedone = true;
  })();
  return "started " + codes.length;
};

"jq, jrun, eefp ready";
