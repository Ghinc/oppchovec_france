// Menu « Région » (OppChoVec 2024 pour toute la France métropolitaine, min-max dans chaque région : analyses/oppchovec_france_2024).
// La Corse (par défaut) garde tous les fichiers et toutes les fonctions de l'appli. Une autre région recharge la page avec ?region=<code> :
// scores, contours et seuils de Jenks viennent de WEB/regions/<code>/ ; les fonctions propres à la Corse (échelle EPCI, Évolution,
// détail des sous-composantes et du calcul, réseau routier, téléchargement du classement) ne sont pas proposées.
// À charger après Leaflet et regions/regions.js, avant les autres scripts de l'appli.
(function () {
  const liste = window.REGIONS_OPPCHOVEC || [];
  const m = /[?&]region=([^&#]+)/.exec((window.location && window.location.search) || '');
  const demande = m ? decodeURIComponent(m[1]) : '94';
  const region = liste.find(r => r.code === demande) || liste.find(r => r.code === '94') || { code: '94', nom: 'Corse' };
  const corse = region.code === '94';
  window.REGION_OPPCHOVEC = region;
  window.REGION_CORSE = corse;
  // Chemin d'un fichier de données de la région, ou null pour la Corse (fichiers habituels de l'appli)
  window.fichierRegion = (base, nom) => corse ? null : `${base}regions/${region.code}/${nom}`;
  // Mots qui désignent le territoire de référence dans les textes de l'appli
  window.TERRITOIRE = corse
    ? { la: 'la Corse', de_la: 'de la Corse', en: 'en Corse', communes: 'communes corses', adj: 'corse' }
    : { la: 'la région', de_la: 'de la région', en: 'dans la région', communes: 'communes de la région', adj: 'de la région' };

  // Hors de Corse : toutes les cartes s'ouvrent sur l'emprise de la région au lieu du centre de la Corse
  if (!corse && window.L && region.bornes) {
    const [[s, o], [n, e]] = region.bornes;
    const creer = L.map;
    L.map = function (el, options) {
      const conteneur = typeof el === 'string' ? document.getElementById(el) : el;
      const larg = (conteneur && conteneur.clientWidth) || 800, haut = (conteneur && conteneur.clientHeight) || 600;
      const lat = (s + n) / 2, merc = y => Math.log(Math.tan(Math.PI / 4 + y * Math.PI / 360));
      const zx = Math.log2(larg * 360 / (256 * (e - o))), zy = Math.log2(haut * 2 * Math.PI / (256 * (merc(n) - merc(s))));
      const zoom = Math.round(10 * Math.min(zx, zy)) / 10 - 0.2;
      return creer.call(this, el, Object.assign({}, options, { center: [lat, (o + e) / 2], zoom }));
    };
  }

  document.addEventListener('DOMContentLoaded', () => {
    const menu = document.getElementById('regionSelect');
    if (menu) {
      for (const r of liste) {
        const opt = document.createElement('option');
        opt.value = r.code;
        opt.textContent = `${r.nom} (${r.communes.toLocaleString('fr-FR')} communes)`;
        if (r.code === region.code) opt.selected = true;
        menu.appendChild(opt);
      }
      menu.addEventListener('change', () => {
        const p = new URLSearchParams(window.location.search);
        if (menu.value === '94') p.delete('region'); else p.set('region', menu.value);
        const q = p.toString();
        window.location.href = window.location.pathname + (q ? '?' + q : '');
      });
    }
    // Boutons de téléchargement : fichier de la région affichée (analyses/oppchovec_france_2024/scripts/exporter_telechargements.py)
    const lien = document.getElementById('telecharger-region');
    if (lien) {
      lien.href = `downloads/regions/${region.code}.xlsx`;
      lien.setAttribute('download', `OppChoVec_2024_${region.nom.replace(/[^\p{L}\p{N}-]+/gu, '_')}.xlsx`);
      const nom = document.getElementById('telecharger-region-nom');
      if (nom) nom.textContent = region.nom;
    }
    if (corse) return;
    // Pas de réseau routier hors de Corse : ligne « Routes principales » des légendes masquée
    const style = document.createElement('style');
    style.textContent = 'div:has(> .legende-routes) { display: none !important; }';
    document.head.appendChild(style);
    // Fonctions propres à la Corse : masquées
    document.querySelectorAll('.reserve-corse').forEach(el => { el.style.display = 'none'; });
    document.title = `OppChoVec — ${region.nom}`;
  });
})();
