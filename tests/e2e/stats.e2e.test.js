'use strict';
// Onglet « Stats » (stats.js) : équivalent du script R oppchovec-visu.R, par région, calculé en Python
// (analyses/oppchovec_france_2024/scripts/stats_regions_web.py → WEB/stats/<code>.json).
// On vérifie que l'indice et les poids de Betti du Python sont ceux de la carte, et que l'onglet s'affiche pour deux régions.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test, avecAppli, sauter, WEB, proche } = require('./helpers/contexte');

const lire = c => JSON.parse(fs.readFileSync(path.join(WEB, 'stats', `${c}.json`), 'utf8'));
const regionsJs = fs.readFileSync(path.join(WEB, 'regions', 'regions.js'), 'utf8');
const REGIONS = JSON.parse(/window\.REGIONS_OPPCHOVEC = (\[[\s\S]*\]);/.exec(regionsJs)[1]);

test('stats : un fichier par région, une ligne par commune de la région', () => {
  for (const r of REGIONS) {
    const s = lire(r.code);
    assert.equal(s.n, r.communes, r.nom);
    assert.equal(s.communes.length, s.n);
    const pk = s.pk.Opp + s.pk.Cho + s.pk.Vec;
    assert.ok(Math.abs(pk - 1) < 1e-3, `${r.nom} : somme des poids ${pk}`);
    assert.ok(s.regression.r2 > 0.9 && s.regression.r2 <= 1, `${r.nom} : R² ${s.regression.r2}`);
    const ocv = s.communes.map(l => l[s.colonnes.indexOf('OppChoVec')]);
    assert.ok(Math.abs(Math.min(...ocv)) < 1e-3 && Math.abs(Math.max(...ocv) - 10) < 1e-3, r.nom);
  }
});

test('stats : poids de Betti et indice du Python = ceux de la carte (Corse), et poids identiques au calcul JS (Bretagne)', { skip: sauter }, async () => {
  await avecAppli(async ({ page }) => {
    const s = lire('94');
    const pk = await page.evaluate(() => referencePk('betti').pk);
    assert.ok(proche(pk[0], s.pk.Opp, 1e-3) && proche(pk[1], s.pk.Cho, 1e-3) && proche(pk[2], s.pk.Vec, 1e-3), JSON.stringify([pk, s.pk]));
    const carte = await page.evaluate(() => indiceFinale);
    const iN = s.colonnes.indexOf('nom'), iO = s.colonnes.indexOf('OppChoVec');
    for (const l of s.communes) assert.ok(Math.abs(carte[l[iN]] - l[iO]) < 2e-3, `${l[iN]} : carte ${carte[l[iN]]}, stats ${l[iO]}`);
    // Bretagne : poids recalculés par calculerPkBetti (script.js) sur les scores 0-1 du fichier de la région
    const s53 = lire('53');
    const pk53 = await page.evaluate(async () => calculerPkBetti(await (await fetch('stage_ambroise/Code/WEB/regions/53/data_scores_0_10.json')).json()));
    assert.ok(proche(pk53[0], s53.pk.Opp, 1e-3) && proche(pk53[1], s53.pk.Cho, 1e-3) && proche(pk53[2], s53.pk.Vec, 1e-3), JSON.stringify([pk53, s53.pk]));
  });
});

test('stats : l\'onglet affiche la région de la carte, puis une autre région choisie dans son menu', { skip: sauter }, async () => {
  await avecAppli(async ({ page, nouvellesErreurs }) => {
    await page.click('.tab-button[data-tab="statstab"]');
    await page.waitForFunction(() => document.getElementById('stats-contenu').dataset.region === '94', null, { timeout: 30000 });
    assert.equal(await page.$eval('#stats-region', m => m.options.length), REGIONS.length);
    assert.match(await page.textContent('#stats-contenu'), /360 communes/);
    assert.ok(await page.isVisible('text=Modèle linéaire'));
    await page.selectOption('#stats-region', '53');
    await page.waitForFunction(() => document.getElementById('stats-contenu').dataset.region === '53', null, { timeout: 30000 });
    assert.match(await page.textContent('#stats-contenu'), /1\s200 communes/);
    // graphiques Plotly (chargé depuis le CDN) : s'il est joignable, les 20 graphiques sont dessinés
    await page.waitForFunction(() => document.getElementById('stats-contenu').dataset.pret === '53' || document.querySelector('.stats-erreur'), null, { timeout: 60000 });
    if (!(await page.$('.stats-erreur'))) assert.equal(await page.$$eval('#stats-contenu .js-plotly-plot', g => g.length), 20);
    // le navigateur de test tourne sans carte graphique : le nuage 3D (WebGL) n'y compile pas ses shaders
    assert.deepEqual(nouvellesErreurs().filter(e => !/gl-shader|WebGL/i.test(e)), []);
  });
});
