// Mise en forme des nombres à l'écran : 5000 → « 5 000 », 2202009 octets → « 2,1 ».
export const fcfa = n => String(n).replace(/\B(?=(\d{3})+$)/g, ' ')
export const mo = octets => (octets / (1024 * 1024)).toFixed(1).replace('.', ',')
