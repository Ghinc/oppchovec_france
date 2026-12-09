'use strict';
// Case « Intégrale de Choquet » : la carte principale passe d'OppChoVec à l'intégrale de Choquet des scores Opp, Cho et Vec
// (capacité du script R oppchovec-visu.R). On vérifie que le calcul JS est celui du Python vérifié contre R (colonne Choquet de
// WEB/stats/<code>.json, ramenée à 0-10 dans la région), en Corse et en Bretagne, et qu'on revient à OppChoVec en décochant.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test, avecAppli, sauter, WEB } = require('./helpers/contexte');
const { demarrerServeur, disponibilite, ERREURS_CONNUES } = require('./helpers/navigateur');

const lire = c => JSON.parse(fs.readFileSync(path.join(WEB, 'stats', `${c}.json`), 'utf8'));
const colonne = (s, nom) => Object.fromEntries(s.communes.map(l => [l[s.colonnes.indexOf('nom')], l[s.colonnes.indexOf(nom)]]));

async function verifierBascule(page, code, commune) {
  const s = lire(code), choquet = colonne(s, 'Choquet'), ocv = colonne(s, 'OppChoVec');
  const ecartMax = (carte, ref) => Math.max(...Object.keys(ref).map(c => Math.abs(carte[c] - ref[c])));
  assert.ok(ecartMax(await page.evaluate(() => indiceFinale), ocv) < 2e-3, 'OppChoVec au départ');
  await page.check('#agregation-choquet');
  await page.waitForFunction(() => agregationChoquet && document.getElementById('tab-oppchovec').textContent === 'Choquet');
  const carte = await page.evaluate(() => indiceFinale);
  assert.equal(Object.keys(carte).length, s.n);
  assert.ok(ecartMax(carte, choquet) < 2e-3, `Choquet : écart max ${ecartMax(carte, choquet)}`);
  // légende, couleurs (seuils de Jenks recalculés sur le Choquet) et infobulle des pondérations
  assert.match(await page.$eval('.info.legend[data-carte-type="oppchovec"]', el => el.textContent), /Intégrale de Choquet/);
  const seuils = await page.evaluate(() => seuilsJenks.oppchovec);
  assert.equal(seuils.length, 6);
  assert.match(await page.$eval('#pk-values-display', el => el.textContent), /Opp \+ Vec : 0,8Cho \+ Vec : 0,8.*Vec 46,7 %/);
  // fiche d'une commune : libellé, pas de fourchette de rang (propre aux poids p_k), escalier de Choquet qui redonne la valeur
  await page.selectOption('#communeSelect', commune);
  await page.click('#validerCommune');
  await page.waitForFunction(n => new RegExp(n).test(document.getElementById('resultCommune').textContent), commune);
  const fiche = await page.$eval('#resultCommune', el => el.textContent);
  const lu = /Intégrale de Choquet : ([\d.]+)\/10/.exec(fiche);
  assert.ok(lu && Math.abs(+lu[1] - choquet[commune]) < 0.006, `${commune} : fiche ${lu && lu[1]}, stats ${choquet[commune]}`);
  assert.ok(!/sensibilité aux pondérations/.test(fiche) && /Voir le calcul de l'intégrale de Choquet/.test(fiche));
  // décocher : retour exact à OppChoVec
  await page.check('#ponderation-betti');
  await page.waitForFunction(() => !agregationChoquet);
  assert.ok(ecartMax(await page.evaluate(() => indiceFinale), ocv) < 2e-3, 'OppChoVec après décochage');
  assert.match(await page.$eval('.info.legend[data-carte-type="oppchovec"]', el => el.textContent), /Score OppChoVec/);
  assert.equal(await page.$eval('#tab-oppchovec', el => el.textContent), 'OppChoVec');
}

test('choquet : la case remplace OppChoVec par le Choquet du script R (Corse), puis revient', { skip: sauter }, async () => {
  await avecAppli(async ({ page, nouvellesErreurs }) => {
    await verifierBascule(page, '94', 'Ajaccio');
    assert.deepEqual(nouvellesErreurs(), []);
  });
});

test('choquet : même calcul que le Python en Bretagne', { skip: sauter }, async () => {
  const dispo = disponibilite();
  const serveur = await demarrerServeur();
  const navigateur = await dispo.playwright.chromium.launch({ executablePath: dispo.exe });
  try {
    const page = await navigateur.newPage({ viewport: { width: 1500, height: 1000 } });
    const erreurs = [];
    page.on('pageerror', e => erreurs.push(e.message));
    page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) erreurs.push(m.text()); });
    await page.goto(`${serveur.url}/index.html?region=53`);
    await page.waitForFunction(() => typeof indiceFinale !== 'undefined' && Object.keys(indiceFinale).length === 1200 && geojsonLayers['oppchovec'], null, { timeout: 90000 });
    await verifierBascule(page, '53', 'Rennes');
    assert.deepEqual(erreurs.filter(e => !ERREURS_CONNUES.some(re => re.test(e))), []);
    await page.close();
  } finally {
    await navigateur.close();
    await serveur.fermer();
  }
});

test('choquet : curseurs de capacité (réglages, Shapley, monotonie, moyenne simple et règle stricte)', { skip: sauter }, async () => {
  await avecAppli(async ({ page, nouvellesErreurs }) => {
    assert.equal(await page.isVisible('#choquet-capacite'), false);
    await page.check('#agregation-choquet');
    await page.waitForFunction(() => agregationChoquet);
    assert.equal(await page.isVisible('#choquet-capacite'), true);
    assert.equal(await page.$eval('#capacite-reglage', m => m.value), 'script');
    assert.equal(await page.textContent('#capacite-shapley'), 'Opp 27 % · Cho 27 % · Vec 47 %');
    // scores 0-1 de la carte, pour recalculer à la main
    const sc = await page.evaluate(() => calculerScores01(indicateursOrigine));
    const minmax10 = o => { const v = Object.values(o), a = Math.min(...v), b = Math.max(...v); return Object.fromEntries(Object.entries(o).map(([k, x]) => [k, (x - a) / (b - a) * 10])); };
    const ecart = (carte, attendu) => Math.max(...Object.keys(attendu).map(c => Math.abs(carte[c] - attendu[c])));
    // moyenne simple : le Choquet est la moyenne des trois scores
    await page.selectOption('#capacite-reglage', 'moyenne');
    assert.equal(await page.evaluate(() => capaciteChoquet[1]), 0.2, 'rien n’est appliqué avant « Recalculer »');
    assert.equal(await page.textContent('#capacite-etat'), 'à appliquer');
    await page.click('#capacite-recalculer');
    await page.waitForFunction(() => Math.abs(capaciteChoquet[1] - 1 / 3) < 1e-12);
    const moyenne = minmax10(Object.fromEntries(Object.entries(sc).map(([c, s]) => [c, (s.Score_Opp + s.Score_Cho + s.Score_Vec) / 3])));
    assert.ok(ecart(await page.evaluate(() => indiceFinale), moyenne) < 1e-9);
    assert.equal(await page.textContent('#capacite-shapley'), 'Opp 33 % · Cho 33 % · Vec 33 %');
    // règle stricte : min(Vec, max(Opp, Cho))
    await page.selectOption('#capacite-reglage', 'stricte');
    await page.click('#capacite-recalculer');
    await page.waitForFunction(() => capaciteChoquet[5] === 1 && capaciteChoquet[1] === 0);
    const regle = minmax10(Object.fromEntries(Object.entries(sc).map(([c, s]) => [c, Math.min(s.Score_Vec, Math.max(s.Score_Opp, s.Score_Cho))])));
    assert.ok(ecart(await page.evaluate(() => indiceFinale), regle) < 1e-9);
    // capacité non monotone : alerte, carte inchangée ; un curseur modifié à la main passe le menu à « Personnalisée »
    const avant = await page.evaluate(() => indiceFinale);
    await page.$eval('#capacite-1', c => { c.value = '0.5'; c.dispatchEvent(new Event('input')); });
    assert.equal(await page.isVisible('#capacite-alerte'), true);
    assert.equal(await page.isDisabled('#capacite-recalculer'), true);
    assert.match(await page.textContent('#capacite-alerte'), /non monotone/);
    assert.equal(ecart(await page.evaluate(() => indiceFinale), avant), 0);
    await page.$eval('#capacite-3', c => { c.value = '0.5'; c.dispatchEvent(new Event('input')); });
    assert.equal(await page.isVisible('#capacite-alerte'), false);
    await page.click('#capacite-recalculer');
    assert.equal(await page.$eval('#capacite-reglage', m => m.value), '');
    assert.equal(await page.evaluate(() => capaciteChoquet[1]), 0.5);
    // retour au script R : mêmes valeurs que le Python (stats/94.json)
    await page.selectOption('#capacite-reglage', 'script');
    await page.click('#capacite-recalculer');
    assert.equal(await page.textContent('#capacite-etat'), 'appliquée à la carte');
    const s = lire('94');
    const ref = colonne(s, 'Choquet');
    assert.ok(ecart(await page.evaluate(() => indiceFinale), ref) < 2e-3);
    await page.check('#ponderation-betti');
    assert.equal(await page.isVisible('#choquet-capacite'), false);
    assert.deepEqual(nouvellesErreurs(), []);
  });
});
