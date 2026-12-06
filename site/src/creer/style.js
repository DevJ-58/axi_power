// Choix de l'écran 3 « Choisis ton style ». Couleurs de la maquette ; le serveur garde les mêmes
// (serveur/style.py) et ne reçoit que le nom de la palette.

export const TEMPLATES = [
  { id: 'seve', nom: 'Sève', texte: 'Blanc et vert, aéré', image: '/medias/d04.jpg', pret: true },
  { id: 'monolithe', nom: 'Monolithe', texte: 'Rouge et noir, contraste fort', image: '/medias/r24.jpg', pret: false },
  { id: 'orbite', nom: 'Orbite', texte: 'Bleu nuit, calme', image: '/medias/b04.jpg', pret: false },
]

export const PALETTES = [
  { id: 'rouge', nom: 'Rouge', couleurs: ['#C8121F', '#141010', '#FFFFFF'] },
  { id: 'vert', nom: 'Vert', couleurs: ['#0A9D52', '#06331D', '#FFFFFF'] },
  { id: 'bleu', nom: 'Bleu', couleurs: ['#2F4BD8', '#0E1630', '#FFFFFF'] },
]

// Types de document de l'écran 2 (valeur envoyée, nom affiché).
export const TYPES_DOCUMENT = [['memoire', 'Mémoire'], ['rapport_stage', 'Rapport de stage'], ['expose', 'Exposé'], ['projet', 'Projet']]

export const DIAPOS_MIN = 8
export const DIAPOS_MAX = 30

// Règle provisoire (maquette) : nombre de diapos conseillé pour chaque durée de soutenance.
const CONSEIL = { 10: 14, 15: 20, 20: 25, 30: 30 }

export function recommandation(duree) {
  return CONSEIL[Number(duree)] ?? CONSEIL[15]
}
