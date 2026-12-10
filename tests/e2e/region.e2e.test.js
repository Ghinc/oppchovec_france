'use strict';
// Menu « Région » (OppChoVec 2024, France métropolitaine, min-max dans chaque région) : la Corse reste la région par défaut ;
// une autre région charge ses propres fichiers (WEB/regions/<code>/), sans erreur, et masque les fonctions propres à la Corse.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test, avecAppli, sauter, WEB, evolutionActive } = require('./helpers/contexte');
const { demarrerServeur, disponibilite, ERREURS_CONNUES } = require('./helpers/navigateur');

const BRETAGNE = '53';
const dataBretagne = JSON.parse(fs.readFileSync(path.join(WEB, 'regions', BRETAGNE, 'data_scores_0_10.json'), 'utf8'));
const regionsJs = fs.readFileSync(path.join(WEB, 'regions', 'regions.js'), 'utf8');
const REGIONS = JSON.parse(/window\.REGIONS_OPPCHOVEC = (\[[\s\S]*\]);/.exec(regionsJs)[1]);

test('région : menu des 13 régions, Corse choisie par défaut', { skip: sauter }, async () => {
  assert.equal(REGIONS.length, 13);
  await avecAppli(async ({ page, nouvellesErreurs }) => {
    assert.deepEqual(nouvellesErreurs(), []);
    const options = await page.$$eval('#regionSelect option', os => os.map(o => [o.value, o.selected]));
    assert.equal(options.length, 13);
    assert.deepEqual(options.filter(o => o[1]).map(o => o[0]), ['94']);
    assert.equal(await page.evaluate(() => window.REGION_CORSE), true);
    assert.equal(await page.isVisible('[data-tab="evolutiontab"]'), evolutionActive);   // site France : pas d'onglet Évolution (config_site.js)
    // Téléchargements : fichier de la Corse et fichier de toutes les régions, servis (pas de 404)
    const liens = await page.$$eval('#telecharger-region, #telecharger-toutes', as => as.map(a => [a.getAttribute('href'), a.getAttribute('download')]));
    assert.deepEqual(liens, [['downloads/regions/94.xlsx', 'OppChoVec_2024_Corse.xlsx'], ['downloads/oppchovec_2024_toutes_regions.xlsx', 'OppChoVec_2024_toutes_regions.xlsx']]);
    for (const [href] of liens) assert.equal(await page.evaluate(h => fetch(h, { method: 'HEAD' }).then(r => r.status), href), 200, href);
    assert.equal(await page.isVisible('#telecharger-region'), true);
  });
});

test('région : la Bretagne charge ses communes, ses scores et ses seuils, sans erreur ni requête en échec', { skip: sauter }, async () => {
  const dispo = disponibilite();
  const serveur = await demarrerServeur();
  const navigateur = await dispo.playwright.chromium.launch({ executablePath: dispo.exe });
  try {
    const page = await navigateur.newPage({ viewport: { width: 1500, height: 1000 } });
    const erreurs = [], echecs = [];
    page.on('pageerror', e => erreurs.push(e.message));
    page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) erreurs.push(m.text()); });
    page.on('response', r => { if (r.status() >= 400) echecs.push(`${r.status()} ${r.url()}`); });
    page.on('dialog', async d => { erreurs.push('alerte : ' + d.message()); await d.accept(); });
    await page.goto(`${serveur.url}/index.html?region=${BRETAGNE}`);
    const n = Object.keys(dataBretagne).length;
    await page.waitForFunction(k => typeof indiceFinale !== 'undefined' && Object.keys(indiceFinale).length === k && geojsonLayers['oppchovec'], n, { timeout: 90000 });
    assert.deepEqual(erreurs.filter(e => !ERREURS_CONNUES.some(re => re.test(e))), []);
    assert.deepEqual(echecs, []);
    assert.equal(await page.evaluate(() => REGION_OPPCHOVEC.nom), 'Bretagne');
    assert.equal(await page.$eval('#regionSelect', s => s.value), BRETAGNE);
    assert.equal(await page.$$eval('#communeSelect option[value]:not([value=""])', os => os.length), n);
    assert.equal(await page.evaluate(() => data_indicateursOriginaux['Rennes'].Opp1), dataBretagne['Rennes'].Opp1);
    // la carte est centrée sur la Bretagne
    const c = await page.evaluate(() => cartes['oppchovec'].getCenter());
    assert.ok(c.lat > 47 && c.lat < 49 && c.lng > -5.5 && c.lng < -1, JSON.stringify(c));
    // fonctions propres à la Corse masquées
    assert.equal(await page.isVisible('[data-tab="evolutiontab"]'), false);
    assert.equal(await page.isVisible('#echelle-epci-pop'), false);
    assert.equal(await page.isVisible('.echelle-epci-titre'), false);
    assert.equal(await page.isVisible('#agregation-choquet'), true);   // seule la case « Intégrale de Choquet » reste dans la barre
    // pas de routes hors de Corse : la ligne de légende est masquée ; infobulles d'Opp3 et Vec4 du calcul France
    assert.ok(await page.$$eval('.legende-routes', els => els.length > 0 && els.every(e => e.offsetParent === null)));
    const desc = await page.evaluate(() => [traductions.fr.descriptions.Indicateur_Opp3, traductions.fr.descriptions.Indicateur_Vec4]);
    assert.ok(!/Muvitarra|couronne comprise, 39/.test(desc[0]), desc[0]);
    assert.ok(/équipements 2025/.test(desc[1]), desc[1]);
    // téléchargement : le bouton de la région pointe sur le fichier de la Bretagne ; le classement corse est masqué
    assert.equal(await page.$eval('#telecharger-region', a => a.getAttribute('href')), 'downloads/regions/53.xlsx');
    assert.equal(await page.$eval('#telecharger-region', a => a.getAttribute('download')), 'OppChoVec_2024_Bretagne.xlsx');
    assert.equal(await page.$eval('#telecharger-region-nom', e => e.textContent), 'Bretagne');
    assert.equal(await page.isVisible('#telecharger-region'), true);
    assert.equal(await page.isVisible('#telecharger-toutes'), true);
    assert.equal(await page.isVisible('a[href="downloads/oppchovec_betti_0_10_trie.xlsx"]'), false);
    assert.equal(await page.evaluate(() => fetch('downloads/regions/53.xlsx', { method: 'HEAD' }).then(r => r.status)), 200);
    // fiche d'une commune : textes rapportés à la région
    await page.selectOption('#communeSelect', 'Rennes');
    await page.click('#validerCommune');
    await page.waitForFunction(() => /Rennes/.test(document.getElementById('resultCommune').textContent));
    const fiche = await page.$eval('#resultCommune', el => el.textContent);
    assert.ok(!/corse/i.test(fiche), 'la fiche ne doit pas parler de la Corse');
    assert.deepEqual(erreurs.filter(e => !ERREURS_CONNUES.some(re => re.test(e))), []);
    await page.close();
  } finally {
    await navigateur.close();
    await serveur.fermer();
  }
});

test('région : poids de Betti, indice et seuils de Jenks (indice, Opp, Cho, Vec) recalculés sur les communes de chacune des 13 régions', { skip: sauter }, async () => {
  const dispo = disponibilite();
  const serveur = await demarrerServeur();
  const navigateur = await dispo.playwright.chromium.launch({ executablePath: dispo.exe });
  try {
    for (const r of REGIONS) {
      const page = await navigateur.newPage();
      await page.goto(`${serveur.url}/index.html${r.code === '94' ? '' : '?region=' + r.code}`);
      await page.waitForFunction(n => typeof indiceFinale !== 'undefined' && Object.keys(indiceFinale).length === n && geojsonLayers['oppchovec'], r.communes, { timeout: 120000 });
      const o = await page.evaluate(async (code) => {
        const jk = v => [0, ...calculerJenksBreaks(v, 5), 10];
        const ecart = (a, b) => Math.max(...a.map((x, i) => Math.abs(x - b[i])));
        const fichier = await (await fetch(code === '94' ? 'stage_ambroise/Code/WEB/data_scores_0_10.json' : `stage_ambroise/Code/WEB/regions/${code}/data_scores_0_10.json`)).json();
        const sc = Object.values(scoresParCommune);
        return {
          pk: referencePk('betti').pk, pkFichier: calculerPkBetti(fichier),
          jenks: [ecart(seuilsJenks.oppchovec, jk(Object.values(indiceFinale))),
                  ...['opp', 'cho', 'vec'].map((k, i) => ecart(seuilsJenks[k], jk(sc.map(v => v[['Score_Opp', 'Score_Cho', 'Score_Vec'][i]]))))],
          libelle: document.getElementById('ponderation-betti-poids').textContent,
        };
      }, r.code);
      const st = JSON.parse(fs.readFileSync(path.join(WEB, 'stats', `${r.code}.json`), 'utf8'));
      assert.ok(o.pk.every((v, i) => Math.abs(v - o.pkFichier[i]) < 1e-12), `${r.nom} : poids recalculés sur la région`);
      assert.ok(Math.abs(o.pk[0] - st.pk.Opp) < 1e-5 && Math.abs(o.pk[1] - st.pk.Cho) < 1e-5 && Math.abs(o.pk[2] - st.pk.Vec) < 1e-5, `${r.nom} : poids = Python`);
      assert.ok(o.jenks.every(e => e < 1e-9), `${r.nom} : seuils de Jenks ${o.jenks}`);
      const p = v => Math.round(v * 100) + ' %';
      assert.equal(o.libelle, `(Opp ${p(o.pk[0])}, Cho ${p(o.pk[1])}, Vec ${p(o.pk[2])})`);
      await page.close();
    }
  } finally {
    await navigateur.close();
    await serveur.fermer();
  }
});
