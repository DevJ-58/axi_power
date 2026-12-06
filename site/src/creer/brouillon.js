// Brouillon de l'écran 2, gardé dans l'onglet : un rafraîchissement ne perd pas la saisie.
// Un seul brouillon : si l'étudiant envoie un autre fichier, ses champs reviennent (pas le logo).
const CLE = 'axi_infos'

export function lireBrouillon() {
  try {
    return JSON.parse(sessionStorage.getItem(CLE)) ?? null
  } catch {
    return null
  }
}

export function ecrireBrouillon(code, champs, { logoChoisi = false, logoEnregistre = false } = {}) {
  sessionStorage.setItem(CLE, JSON.stringify({ code, champs, logoChoisi, logoEnregistre }))
}

// Brouillon de l'écran 3 : template, palette, nombre de diapos, curseur touché ou non, accord pour l'IA.
const CLE_STYLE = 'axi_style'

export function lireStyle() {
  try {
    return JSON.parse(sessionStorage.getItem(CLE_STYLE)) ?? null
  } catch {
    return null
  }
}

export function ecrireStyle(code, { template, palette, nb, nbTouche, consentement }) {
  sessionStorage.setItem(CLE_STYLE, JSON.stringify({ code, template, palette, nb, nbTouche, consentement }))
}
