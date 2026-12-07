// Onglet « Stats » : équivalent du script R oppchovec-visu.R (histogrammes, modèle linéaire et ANOVA, nuage 3D,
// ACP des scores et des indicateurs, intégrale de Choquet), pour chaque région.
// Les calculs sont faits en Python (analyses/oppchovec_france_2024/scripts/stats_regions_web.py → stats/<code>.json),
// sur l'indice affiché par l'appli (poids de Betti de la région) ; ici on ne fait qu'afficher, avec Plotly.
(function () {
  'use strict';
  const PLOTLY = 'https://cdn.plot.ly/plotly-2.35.2.min.js';
  const BASE = 'stage_ambroise/Code/WEB/stats/';
  const COUL = { Opp: '#4a90e2', Cho: '#e67e22', Vec: '#27ae60', OppChoVec: '#8e44ad', sup: '#7f8c8d' };
  const NOMS = {
    OppChoVec: 'OppChoVec (0-10)', Opp: 'Score Opp (0-10)', Cho: 'Score Cho (0-10)', Vec: 'Score Vec (0-10)', population: 'Population 2023',
    log_population: 'log(population)', Opp1: 'Opp1 diplôme', Opp2: 'Opp2 mixité sociale', Opp3: 'Opp3 mobilité', Opp4: 'Opp4 numérique',
    Cho1: 'Cho1 hors QPV', Cho2: 'Cho2 droit de vote', Vec1: 'Vec1 revenu', Vec2: 'Vec2 logement', Vec3: 'Vec3 emploi stable', Vec4: 'Vec4 services'
  };
  const COURT = { OppChoVec: 'OppChoVec', Opp: 'Opp', Cho: 'Cho', Vec: 'Vec', population: 'pop.', log_population: 'log(pop.)' };
  const INDICATEURS = ['Opp1', 'Opp2', 'Opp3', 'Opp4', 'Cho1', 'Cho2', 'Vec1', 'Vec2', 'Vec3', 'Vec4'];
  const CONFIG = { displaylogo: false, responsive: true, locale: 'fr', modeBarButtonsToRemove: ['lasso2d', 'select2d'] };
  const cache = {};
  let plotlyPromesse = null, initialise = false;

  const fmt = (v, d = 2) => (v === null || v === undefined || !isFinite(v)) ? '' :
    Number(v).toLocaleString('fr-FR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const fmtP = p => (p === null || p === undefined) ? '' : (p < 2.2e-16 ? '< 2,2e-16' : (p < 0.001 ? p.toExponential(1).replace('.', ',') : fmt(p, 3)));
  const etoiles = p => p === null ? '' : p < 0.001 ? '***' : p < 0.01 ? '**' : p < 0.05 ? '*' : p < 0.1 ? '.' : '';

  function chargerPlotly() {
    if (window.Plotly) return Promise.resolve(window.Plotly);
    if (!plotlyPromesse) {
      plotlyPromesse = new Promise((ok, ko) => {
        const s = document.createElement('script');
        s.src = PLOTLY; s.onload = () => ok(window.Plotly); s.onerror = () => { plotlyPromesse = null; ko(new Error('Plotly indisponible')); };
        document.head.appendChild(s);
      });
    }
    return plotlyPromesse;
  }

  function chargerStats(code) {
    if (!cache[code]) cache[code] = fetch(`${BASE}${code}.json?v=20261207b`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
    return cache[code];
  }

  function colonne(s, nom) { const i = s.colonnes.indexOf(nom); return s.communes.map(l => l[i]); }

  // ---------- tableaux ----------
  function tableauResume(s) {
    const vars = ['OppChoVec', 'Opp', 'Cho', 'Vec', ...INDICATEURS, 'population'];
    const cols = [['min', 'Min'], ['q1', '1er quartile'], ['mediane', 'Médiane'], ['moyenne', 'Moyenne'], ['q3', '3e quartile'], ['max', 'Max']];
    const dec = v => v === 'population' || v === 'Vec1' || v === 'Vec4' ? 0 : (v === 'Opp4' || v === 'Cho2' ? 1 : (['OppChoVec', 'Opp', 'Cho', 'Vec'].includes(v) ? 2 : 3));
    return `<table class="stats-table"><thead><tr><th></th>${cols.map(c => `<th>${c[1]}</th>`).join('')}</tr></thead><tbody>` +
      vars.map(v => `<tr><th>${NOMS[v]}</th>${cols.map(c => `<td>${fmt(s.resume[v][c[0]], dec(v))}</td>`).join('')}</tr>`).join('') + '</tbody></table>';
  }

  function tableauRegression(s) {
    const r = s.regression;
    return `<table class="stats-table"><thead><tr><th></th><th>Estimation</th><th>Erreur type</th><th>t</th><th>p</th><th></th></tr></thead><tbody>` +
      r.coefficients.map(c => `<tr><th>${c.terme}</th><td>${fmt(c.estimation, 4)}</td><td>${fmt(c.erreur_type, 4)}</td><td>${fmt(c.t, 1)}</td><td>${fmtP(c.p)}</td><td>${etoiles(c.p)}</td></tr>`).join('') +
      `</tbody></table>
      <p class="stats-note">Erreur résiduelle : ${fmt(r.erreur_residuelle, 3)} sur ${r.ddl[1]} degrés de liberté.
      R² = ${fmt(r.r2, 4)}, R² ajusté = ${fmt(r.r2_ajuste, 4)}. F = ${fmt(r.f, 1)} sur ${r.ddl[0]} et ${r.ddl[1]} ddl, p ${fmtP(r.p_f).startsWith('<') ? '' : '= '}${fmtP(r.p_f)}.
      Résidus : min ${fmt(r.residus.min, 2)}, médiane ${fmt(r.residus.mediane, 2)}, max ${fmt(r.residus.max, 2)}.
      Codes : *** p &lt; 0,001 ; ** p &lt; 0,01 ; * p &lt; 0,05 ; . p &lt; 0,1.</p>`;
  }

  function tableauAnova(s) {
    return `<table class="stats-table"><thead><tr><th></th><th>ddl</th><th>Somme des carrés</th><th>Carré moyen</th><th>F</th><th>p</th><th></th></tr></thead><tbody>` +
      s.anova.map(a => `<tr><th>${a.terme}</th><td>${a.ddl}</td><td>${fmt(a.somme_carres, 1)}</td><td>${fmt(a.carre_moyen, 2)}</td><td>${fmt(a.f, 1)}</td><td>${fmtP(a.p)}</td><td>${etoiles(a.p)}</td></tr>`).join('') +
      `</tbody></table><p class="stats-note">Sommes de carrés séquentielles (type I, comme <code>aov</code> de R) : chaque score est testé après ceux qui le précèdent (Opp, puis Cho, puis Vec).</p>`;
  }

  function tableauChoquet(s) {
    const c = s.choquet.coalitions;
    const ens = [['{Opp}', 'Opp'], ['{Cho}', 'Cho'], ['{Vec}', 'Vec'], ['{Opp, Cho}', 'Opp+Cho'], ['{Opp, Vec}', 'Opp+Vec'], ['{Cho, Vec}', 'Cho+Vec'], ['{Opp, Cho, Vec}', 'Opp+Cho+Vec']];
    return `<table class="stats-table stats-table-court"><thead><tr><th>Coalition</th><th>μ</th></tr></thead><tbody>` +
      ens.map(e => `<tr><th>${e[0]}</th><td>${fmt(c[e[1]], 1)}</td></tr>`).join('') + '</tbody></table>' +
      `<p class="stats-note">Capacité du script R (<code>capacity(c(0, 0.2, 0.2, 0.2, 0.4, 0.8, 0.8, 1))</code>, que kappalab lit dans l'ordre ∅, {1}, {2}, {3}, {1,2}, {1,3}, {2,3}, {1,2,3}, avec 1 = Opp, 2 = Cho, 3 = Vec),
      appliquée aux scores Opp, Cho, Vec entre 0 et 1, puis ramenée à 0-10 dans la région.
      Corrélation avec OppChoVec : Pearson ${fmt(s.choquet.pearson, 3)}, Spearman (rangs) ${fmt(s.choquet.spearman, 3)}.</p>`;
  }

  // ---------- graphiques ----------
  const axe = (titre, extra) => Object.assign({ title: { text: titre, font: { size: 12 } }, zeroline: false }, extra || {});
  const marges = { l: 50, r: 15, t: 35, b: 45 };

  // classes et effectifs de hist() de R (Sturges, pretty(), intervalles ]a, b]), calculés en Python
  function histogramme(div, h, titre, couleur) {
    const b = h.breaks, x = h.counts.map((_, i) => (b[i] + b[i + 1]) / 2), w = h.counts.map((_, i) => b[i + 1] - b[i]);
    const lib = h.counts.map((_, i) => `${i === 0 ? '[' : ']'}${fmt(b[i], 3).replace(/,?0+$/, '')} ; ${fmt(b[i + 1], 3).replace(/,?0+$/, '')}]`);
    const trace = { type: 'bar', x, y: h.counts, width: w, customdata: lib, marker: { color: couleur, line: { color: '#fff', width: 0.5 } },
      hovertemplate: '%{customdata}<br>%{y} communes<extra></extra>' };
    return Plotly.newPlot(div, [trace], { title: { text: titre, font: { size: 13 } }, margin: marges, bargap: 0.02,
      xaxis: axe(''), yaxis: axe('Communes') }, CONFIG);
  }

  function cercle(div, a, titre) {
    const t = Array.from({ length: 101 }, (_, i) => 2 * Math.PI * i / 100);
    const traces = [{ x: t.map(Math.cos), y: t.map(Math.sin), mode: 'lines', line: { color: '#bbb', width: 1 }, hoverinfo: 'skip', showlegend: false }];
    const fleche = (nom, xy, sup) => {
      const coul = sup ? COUL.sup : (COUL[nom] || COUL[nom.slice(0, 3)] || '#333');
      traces.push({ x: [0, xy[0]], y: [0, xy[1]], mode: 'lines+markers+text', text: ['', COURT[nom] || nom], textposition: xy[0] >= 0 ? 'middle right' : 'middle left',
        textfont: { size: 11, color: coul }, line: { color: coul, width: 2, dash: sup ? 'dash' : 'solid' }, marker: { size: [0, 6], color: coul },
        hovertemplate: `${NOMS[nom] || nom}<br>Dim 1 : %{x:.3f}<br>Dim 2 : %{y:.3f}<extra>${sup ? 'supplémentaire' : 'active'}</extra>`, showlegend: false });
    };
    Object.entries(a.variables).forEach(([k, v]) => fleche(k, v, false));
    Object.entries(a.supplementaires || {}).forEach(([k, v]) => fleche(k, v, true));
    return Plotly.newPlot(div, traces, { title: { text: titre, font: { size: 13 } }, margin: marges,
      xaxis: axe(`Dim 1 (${fmt(a.inertie_pct[0], 1)} %)`, { range: [-1.6, 1.6], zeroline: true, constrain: 'domain' }),
      yaxis: axe(`Dim 2 (${fmt(a.inertie_pct[1], 1)} %)`, { range: [-1.15, 1.15], zeroline: true, scaleanchor: 'x', constrain: 'domain' }) }, CONFIG);
  }

  function nuageIndividus(div, s, a, couleur, titreCouleur, titre, avecModalites) {
    const noms = colonne(s, 'nom');
    const traces = [{
      type: 'scattergl', mode: 'markers', x: a.individus.map(p => p[0]), y: a.individus.map(p => p[1]), text: noms,
      marker: { size: 4, color: couleur, colorscale: 'Viridis', showscale: true, colorbar: { title: { text: titreCouleur, side: 'right' }, thickness: 12 }, opacity: 0.75 },
      hovertemplate: '%{text}<br>Dim 1 : %{x:.2f}<br>Dim 2 : %{y:.2f}<extra></extra>', showlegend: false
    }];
    if (avecModalites && a.modalites) {
      const m = Object.entries(a.modalites);
      traces.push({ type: 'scatter', mode: 'markers+text', x: m.map(e => e[1].coord[0]), y: m.map(e => e[1].coord[1]), text: m.map(e => e[0]),
        textposition: 'top center', textfont: { size: 11, color: '#c0392b' }, marker: { symbol: 'square', size: 9, color: '#c0392b', line: { color: '#fff', width: 1 } },
        customdata: m.map(e => e[1].effectif), hovertemplate: 'classe %{text} (%{customdata} communes)<br>centre : %{x:.2f} ; %{y:.2f}<extra>classe d\'OppChoVec</extra>', showlegend: false });
    }
    return Plotly.newPlot(div, traces, { title: { text: titre, font: { size: 13 } }, margin: marges,
      xaxis: axe(`Dim 1 (${fmt(a.inertie_pct[0], 1)} %)`, { zeroline: true }), yaxis: axe(`Dim 2 (${fmt(a.inertie_pct[1], 1)} %)`, { zeroline: true }) }, CONFIG);
  }

  function inerties(a) {
    return `Valeurs propres : ${a.valeurs_propres.map((v, i) => `${fmt(v, 2)} (${fmt(a.inertie_pct[i], 1)} %)`).join(' ; ')}.`;
  }

  // ---------- page ----------
  function squelette(s) {
    const pk = s.pk;
    return `
      <p class="stats-intro">${s.n.toLocaleString('fr-FR')} communes. Indice OppChoVec tel que la carte l'affiche : poids de Betti calculés dans la région
        (Opp ${fmt(pk.Opp, 3)}, Cho ${fmt(pk.Cho, 3)}, Vec ${fmt(pk.Vec, 3)}), min-max 0-10 dans la région. Valeurs d'origine : les curseurs de la carte n'agissent pas sur cet onglet.</p>
      <section class="stats-bloc"><h3>1. Distribution des scores</h3>
        <div class="stats-grille stats-grille-3"><div id="stats-h-Opp" class="stats-graphe"></div><div id="stats-h-Cho" class="stats-graphe"></div><div id="stats-h-Vec" class="stats-graphe"></div></div></section>
      <section class="stats-bloc"><h3>2. OppChoVec expliqué par Opp, Cho et Vec</h3>
        <div class="stats-grille stats-grille-2"><div><h4>Modèle linéaire <code>lm(OppChoVec ~ Opp + Cho + Vec)</code></h4>${tableauRegression(s)}</div>
        <div><h4>Analyse de variance <code>aov(…)</code></h4>${tableauAnova(s)}</div></div></section>
      <section class="stats-bloc"><h3>3. Nuage en 3 dimensions</h3>
        <p class="stats-note">Opp, Cho et OppChoVec ; la couleur donne le score Vec. On peut faire tourner le nuage à la souris.</p>
        <div id="stats-3d" class="stats-graphe stats-graphe-grand"></div></section>
      <section class="stats-bloc"><h3>4. ACP des trois scores</h3>
        <p class="stats-note">Variables actives : Opp, Cho, Vec (0-10), centrées-réduites. Supplémentaires (en pointillés) : OppChoVec, population, log(population).
          ${inerties(s.acp_scores)} Part de la variance d'OppChoVec expliquée par log(population) : R² = ${fmt(s.r2_log_population, 3)}.</p>
        <div class="stats-grille stats-grille-2"><div id="stats-acp1-var" class="stats-graphe stats-graphe-carre"></div><div id="stats-acp1-ind" class="stats-graphe stats-graphe-carre"></div></div></section>
      <section class="stats-bloc"><h3>5. Les dix indicateurs</h3>
        <details class="stats-details"><summary>Résumé des variables (<code>summary</code>)</summary>${tableauResume(s)}</details>
        <div class="stats-grille stats-grille-5">${INDICATEURS.map(i => `<div id="stats-h-${i}" class="stats-graphe stats-graphe-petit"></div>`).join('')}</div>
        <h4>ACP des dix indicateurs</h4>
        <p class="stats-note">Variables actives : les dix indicateurs bruts, centrés-réduits. Supplémentaires : OppChoVec, population, log(population) (en pointillés),
          et la classe d'OppChoVec de la carte (5 classes de Jenks, carrés rouges au centre de chaque classe). ${inerties(s.acp_indicateurs)}</p>
        <div class="stats-grille stats-grille-3"><div id="stats-acp2-var" class="stats-graphe stats-graphe-carre"></div>
          <div id="stats-acp2-pop" class="stats-graphe stats-graphe-carre"></div><div id="stats-acp2-ocv" class="stats-graphe stats-graphe-carre"></div></div></section>
      <section class="stats-bloc"><h3>6. Intégrale de Choquet</h3>
        <div class="stats-grille stats-grille-2"><div>${tableauChoquet(s)}</div><div id="stats-choquet" class="stats-graphe stats-graphe-carre"></div></div></section>`;
  }

  async function dessiner(s) {
    const Plotly = await chargerPlotly();
    const noms = colonne(s, 'nom'), ocv = colonne(s, 'OppChoVec'), pop = colonne(s, 'population');
    const logpop = pop.map(Math.log);
    for (const d of ['Opp', 'Cho', 'Vec']) await histogramme(`stats-h-${d}`, s.histogrammes[d], NOMS[d], COUL[d]);
    for (const i of INDICATEURS) await histogramme(`stats-h-${i}`, s.histogrammes[i], NOMS[i], COUL[i.slice(0, 3)]);
    await Plotly.newPlot('stats-3d', [{
      type: 'scatter3d', mode: 'markers', x: colonne(s, 'Opp'), y: colonne(s, 'Cho'), z: ocv, text: noms,
      marker: { size: 2.5, color: colonne(s, 'Vec'), colorscale: 'Viridis', showscale: true, colorbar: { title: { text: 'Vec' }, thickness: 12 } },
      hovertemplate: '%{text}<br>Opp %{x:.2f} · Cho %{y:.2f}<br>OppChoVec %{z:.2f}<extra></extra>'
    }], { margin: { l: 0, r: 0, t: 10, b: 0 }, scene: { xaxis: { title: 'Opp' }, yaxis: { title: 'Cho' }, zaxis: { title: 'OppChoVec' } } }, CONFIG);
    await cercle('stats-acp1-var', s.acp_scores, 'Cercle des corrélations');
    await nuageIndividus('stats-acp1-ind', s, s.acp_scores, logpop, 'log(pop.)', 'Communes, couleur : log(population)');
    await cercle('stats-acp2-var', s.acp_indicateurs, 'Cercle des corrélations');
    await nuageIndividus('stats-acp2-pop', s, s.acp_indicateurs, logpop, 'log(pop.)', 'Couleur : log(population)', true);
    await nuageIndividus('stats-acp2-ocv', s, s.acp_indicateurs, ocv, 'OppChoVec', 'Couleur : OppChoVec', true);
    await Plotly.newPlot('stats-choquet', [
      { type: 'scattergl', mode: 'markers', x: ocv, y: colonne(s, 'Choquet'), text: noms, marker: { size: 4, color: COUL.OppChoVec, opacity: 0.6 },
        hovertemplate: '%{text}<br>OppChoVec %{x:.2f}<br>Choquet %{y:.2f}<extra></extra>', showlegend: false },
      { x: [0, 10], y: [0, 10], mode: 'lines', line: { color: '#aaa', dash: 'dot', width: 1 }, hoverinfo: 'skip', showlegend: false }
    ], { title: { text: 'OppChoVec et intégrale de Choquet (0-10)', font: { size: 13 } }, margin: marges,
      xaxis: axe('OppChoVec (Betti)', { range: [-0.3, 10.3] }), yaxis: axe('Choquet', { range: [-0.3, 10.3], scaleanchor: 'x' }) }, CONFIG);
  }

  async function afficher(code) {
    const zone = document.getElementById('stats-contenu');
    zone.innerHTML = '<p class="stats-note">Chargement…</p>';
    try {
      const s = await chargerStats(code);
      if (document.getElementById('stats-region').value !== code) return;   // une autre région a été choisie entre-temps
      zone.innerHTML = squelette(s);
      zone.dataset.region = code;
      try { await dessiner(s); }
      catch (e) { zone.insertAdjacentHTML('afterbegin', `<p class="stats-erreur">Graphiques indisponibles (${e.message}) : seuls les tableaux sont affichés.</p>`); }
      zone.dataset.pret = code;
    } catch (e) {
      zone.innerHTML = `<p class="stats-erreur">Statistiques introuvables pour cette région (${e.message}).</p>`;
    }
  }

  window.initialiserOngletStats = function () {
    if (initialise) {
      document.querySelectorAll('#stats-contenu .js-plotly-plot').forEach(g => window.Plotly && Plotly.Plots.resize(g));
      return;
    }
    initialise = true;
    const menu = document.getElementById('stats-region');
    const regions = (window.REGIONS_OPPCHOVEC || [{ code: '94', nom: 'Corse' }]);
    menu.innerHTML = regions.map(r => `<option value="${r.code}">${r.nom}</option>`).join('');
    menu.value = (window.REGION_OPPCHOVEC && window.REGION_OPPCHOVEC.code) || '94';
    menu.addEventListener('change', () => afficher(menu.value));
    afficher(menu.value);
  };

  document.addEventListener('DOMContentLoaded', () => {
    const b = document.querySelector('.tab-button[data-tab="statstab"]');
    if (b) b.addEventListener('click', () => setTimeout(window.initialiserOngletStats, 0));
  });
})();
