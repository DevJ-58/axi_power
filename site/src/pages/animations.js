// Animations de l'accueil, reprises du script de design/maquette/accueil.html.
// demarrerAnimations(racine) lance tout et renvoie une fonction qui nettoie tout en quittant la page.
import { gsap } from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import Lenis from 'lenis'

export function demarrerAnimations(racine) {
  const calme = typeof window.matchMedia !== 'function' || window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const $ = s => racine.querySelector(s)
  const $$ = s => [...racine.querySelectorAll(s)]
  const nettoyages = []
  const ecouter = (cible, type, fn) => { cible.addEventListener(type, fn); nettoyages.push(() => cible.removeEventListener(type, fn)) }

  const ctx = gsap.context(() => {
    /* menu */
    const burger = $('.burger'), menu = $('.menu')
    ecouter(burger, 'click', () => {
      const o = document.body.classList.toggle('menu-ouvert')
      burger.setAttribute('aria-expanded', o); burger.setAttribute('aria-label', o ? 'Fermer le menu' : 'Ouvrir le menu')
      menu.setAttribute('aria-hidden', !o)
    })
    const fermerMenu = () => { if (document.body.classList.contains('menu-ouvert')) burger.click() }
    ecouter(window, 'keydown', e => { if (e.key === 'Escape') fermerMenu() })
    $$('.menu nav a').forEach(a => ecouter(a, 'click', fermerMenu))
    const apercu = $('.m-apercu')
    $$('.menu nav a').forEach((a, i) => {
      const changer = () => {
        const img = apercu.querySelector('img'), src = `/medias/${a.dataset.apercu}.jpg`
        if (img.getAttribute('src') === src) return
        gsap.timeline().to(apercu, { rotate: i % 2 ? 5 : -7, scale: .9, duration: .18, ease: 'power2.in', onComplete: () => img.setAttribute('src', src) })
          .to(apercu, { rotate: i % 2 ? 3 : -4, scale: 1, duration: .5, ease: 'back.out(2)' })
        gsap.to('.m-objet', { rotate: (i - 2) * 14, y: (i - 2) * -14, duration: .8, ease: 'power3.out' })
      }
      ecouter(a, 'pointerenter', changer); ecouter(a, 'focus', changer)
    })

    /* boutons magnétiques */
    $$('.magnetique').forEach(b => {
      ecouter(b, 'pointermove', e => {
        const r = b.getBoundingClientRect()
        gsap.to(b, { x: (e.clientX - r.left - r.width / 2) * .3, y: (e.clientY - r.top - r.height / 2) * .4, duration: .4, ease: 'power3.out' })
      })
      ecouter(b, 'pointerleave', () => gsap.to(b, { x: 0, y: 0, duration: .7, ease: 'elastic.out(1,.4)' }))
    })

    if (calme) {
      $$('.sig-diapo').forEach(d => Object.assign(d.style, { opacity: 1, position: 'relative', left: 'auto', top: 'auto', width: '100%', marginTop: '12px' }))
      return
    }

    gsap.registerPlugin(ScrollTrigger) // seulement ici : il exige matchMedia, absent en mode calme ou en test
    const lenis = new Lenis({ lerp: .09 })
    lenis.on('scroll', ScrollTrigger.update)
    const raf = t => lenis.raf(t * 1000)
    gsap.ticker.add(raf); gsap.ticker.lagSmoothing(0)
    nettoyages.push(() => { gsap.ticker.remove(raf); gsap.ticker.lagSmoothing(500, 33); lenis.destroy() })

    /* ── accueil ── */
    const acc = $('.accueil'), cadre = acc.querySelector('.h-cadre')
    const porte = acc.querySelector('.porte'), pt = acc.querySelector('.point'), monde = acc.querySelector('.monde')
    const orbites = [...acc.querySelectorAll('.carte-o')]
    const TROU = { x: .469, y: .503, r: .155 }   // centre et rayon du trou, mesurés sur l'image
    const etat = { s: 1, rot: 0, ouv: 1, sortie: 0, angle: 0, entree: 0, vis: 1 }

    function poser() {
      const w = porte.offsetWidth, W = cadre.clientWidth, H = cadre.clientHeight
      const haut = parseFloat(getComputedStyle(porte).top)
      const cx = W / 2 + (TROU.x - .5) * w, cy = haut + (TROU.y - .5) * w
      porte.style.transformOrigin = `${TROU.x * 100}% ${TROU.y * 100}%`
      porte.style.transform = `translate(-50%,-50%) scale(${etat.s * (.4 + .6 * etat.entree)}) rotate(${etat.rot - (1 - etat.entree) * 40}deg)`
      porte.style.opacity = etat.entree * etat.vis
      monde.style.setProperty('--cx', cx + 'px'); monde.style.setProperty('--cy', cy + 'px')
      monde.style.setProperty('--r', (TROU.r * w * etat.s * .98 * etat.entree) + 'px')
      /* le point : au centre du trou, il s'envole quand on plonge */
      const d = .13 * w * Math.min(etat.s, 3) * etat.entree, k = Math.min(1, (etat.s - 1) / 5)
      pt.style.width = d + 'px'
      pt.style.transform = `translate(${cx - d / 2 - k * w * .9}px, ${cy - .015 * w * etat.s - d / 2 - k * w * .7}px)`
      pt.style.opacity = (1 - k) * etat.entree
      /* les diapos tournent sur une ellipse autour du « a » ; devant quand elles passent en bas */
      const mob = W < 860, Rx = Math.min(W * (mob ? .44 : .36), 560) * etat.ouv, Ry = (mob ? .06 : .075) * H * etat.ouv
      orbites.forEach((c, i) => {
        const a = etat.angle + i / orbites.length * Math.PI * 2, sn = Math.sin(a), co = Math.cos(a)
        const prof = (sn + 1) / 2, sc = (.62 + .5 * prof) * (1 + etat.sortie * 1.6)
        c.style.zIndex = sn > 0 ? 4 : 2
        c.style.opacity = Math.min(1, etat.entree * 1.5) * (1 - etat.sortie) * (.55 + .45 * prof)
        c.style.transform = `translate(${cx + co * Rx - c.offsetWidth / 2}px, ${cy + sn * Ry - c.offsetHeight / 2}px) scale(${sc}) rotateY(${-co * 28}deg) rotate(${co * 6}deg)`
      })
    }
    /* rotation continue de l'orbite */
    const tourner = (t, dt) => { etat.angle += dt / 1000 * .22 * (1 + etat.sortie * 6); poser() }
    gsap.ticker.add(tourner)
    nettoyages.push(() => gsap.ticker.remove(tourner))
    ecouter(window, 'resize', poser)

    /* entrée : un seul moment orchestré */
    gsap.timeline({ defaults: { ease: 'expo.out' } })
      .from('.h-titre .ligne>span', { yPercent: 110, duration: 1.3, stagger: .12 })
      .to(etat, { entree: 1, duration: 1.8, ease: 'expo.out' }, .2)
      .from('.h-bas>*', { y: 30, opacity: 0, duration: 1, stagger: .1 }, .7)
      .from('.h-plonge', { opacity: 0, duration: .8 }, 1.2)

    /* défilement : le titre s'en va, les diapos s'écartent, puis on plonge dans l'anneau */
    gsap.timeline({ scrollTrigger: { trigger: '.accueil', start: 'top top', end: 'bottom bottom', scrub: .6 } })
      .to('.h-titre', { yPercent: -60, opacity: 0, duration: .6, ease: 'power2.in' }, 0)
      .to('.h-bas, .h-plonge', { y: 50, opacity: 0, duration: .5, ease: 'power2.in' }, 0)
      .to(etat, { ouv: 1.9, sortie: 1, duration: .9, ease: 'power2.in' }, .1)
      .to(etat, { s: 26, rot: -14, duration: 2, ease: 'power3.in' }, .7)
      .to(etat, { vis: 0, duration: .25 }, 2.45)

    /* signature : document qui se déplie en diapos */
    const grille = [[-36, -30, -6], [0, -36, 3], [36, -30, -4], [-36, 22, 5], [0, 28, -3], [36, 22, 4]]
    const st = gsap.timeline({ scrollTrigger: { trigger: '.signature', start: 'top top', end: 'bottom bottom', scrub: .8 } })
    st.to('.scan', { opacity: 1, duration: .1 })
      .to('.scan', { top: '100%', duration: 1.4, ease: 'none' })
      .to('.scan', { opacity: 0, duration: .1 })
      .to('.etat:nth-child(1)', { opacity: 0, duration: .2 }, 1.2)
      .to('.etat:nth-child(2)', { opacity: 1, duration: .2 }, 1.3)
    $$('.sig-page .bloc').forEach((b, i) => {
      st.to(b, { backgroundColor: 'rgba(200,18,31,.10)', outline: '1.5px solid #C8121F', outlineOffset: '4px', duration: .15 }, .3 + i * .25)
        .to(b.querySelector('.src'), { opacity: 1, duration: .15 }, .35 + i * .25)
    })
    st.to('.etat:nth-child(2)', { opacity: 0, duration: .2 }, 2.6)
      .to('.etat:nth-child(3)', { opacity: 1, duration: .2 }, 2.7)
      .to('.sig-page', { scale: .55, rotateX: 55, opacity: 0, duration: 1, ease: 'power2.in' }, 2.6)
      .to('.sig-page .src', { opacity: 0, duration: .2 }, 2.6)
    $$('.sig-diapo').forEach((d, i) => {
      const [x, y, r] = grille[i]
      st.fromTo(d, { xPercent: 0, yPercent: 0, scale: .25, rotate: 0, opacity: 0 },
        { xPercent: x * 3.1, yPercent: y * 2.5, scale: 1, rotate: r, opacity: 1, duration: 1.1, ease: 'expo.out' }, 2.9 + i * .12)
    })
    st.to('.compteur', { opacity: 1, duration: .3 }, 4.2).to({}, { duration: .6 })

    /* portail 2 : la diapo se redresse, grandit jusqu'à remplir l'écran, puis devient le rose des étapes */
    const couvre = () => { const e = $('.ecran'); return Math.max(innerWidth / e.offsetWidth, innerHeight / e.offsetHeight) * 1.08 }
    gsap.timeline({ scrollTrigger: { trigger: '.p-diapo', start: 'top top', end: 'bottom bottom', scrub: .6, invalidateOnRefresh: true } })
      .fromTo('.ecran', { rotateX: 22, rotateY: -18, rotateZ: 4, scale: .8 }, { rotateX: 0, rotateY: 0, rotateZ: 0, scale: 1, top: '52%', duration: 1, ease: 'power2.out' }, 0)
      .to('.p-diapo .p-texte', { opacity: 0, y: -50, duration: .4 }, .7)
      .to('.ecran', { scale: couvre, top: '50%', borderRadius: 0, duration: 1.4, ease: 'power3.in' }, 1.1)
      .to('.voile-rose', { opacity: 1, duration: .5 }, 2.2)

    /* étapes : l'anneau de fond tourne avec le défilement */
    gsap.to('.anneau-fond', { rotate: 120, yPercent: 30, ease: 'none', scrollTrigger: { trigger: '.etapes', start: 'top bottom', end: 'bottom top', scrub: true } })
    /* tarifs : objets en parallaxe */
    gsap.fromTo('.tarifs .t1', { yPercent: 80 }, { yPercent: -120, rotate: 40, ease: 'none', scrollTrigger: { trigger: '.tarifs', start: 'top bottom', end: 'bottom top', scrub: true } })
    gsap.fromTo('.tarifs .t2', { yPercent: -40, rotate: -30 }, { yPercent: 140, rotate: 60, ease: 'none', scrollTrigger: { trigger: '.tarifs', start: 'top bottom', end: 'bottom top', scrub: true } })

    /* portail 3 : la bille rouge grossit et avale l'écran, on arrive dans le pied rouge */
    const avale = () => Math.hypot(innerWidth, innerHeight) / 120 * 2.3
    gsap.timeline({ scrollTrigger: { trigger: '.p-point', start: 'top top', end: 'bottom bottom', scrub: .6, invalidateOnRefresh: true } })
      .fromTo('.p-point .bille', { scale: .2, y: 120 }, { scale: 1, y: 0, duration: .6, ease: 'back.out(2)' }, 0)
      .to('.p-point .p-texte', { opacity: 0, scale: .9, duration: .4 }, .7)
      .to('.p-point .bille', { scale: 3, duration: .5, ease: 'power2.in' }, .8)
      .to('.p-point .bille', { scale: avale, duration: 1, ease: 'power3.in' }, 1.3)
      .set('.p-point .disque', { scale: 3 }, 1.3)
      .to('.p-point .disque', { scale: avale, duration: 1, ease: 'power3.in' }, 1.3)
      .to('.p-point .disque', { opacity: 1, duration: .5, ease: 'none' }, 1.6)
      .to('.p-point .bille', { opacity: 0, duration: .35, ease: 'none' }, 1.85)

    /* vagues animées */
    gsap.to('#vague2', { attr: { d: 'M0,60 C240,120 480,0 720,60 C960,120 1200,0 1440,60 L1440,120 L0,120 Z' }, duration: 3.5, repeat: -1, yoyo: true, ease: 'sine.inOut' })

    /* cartes empilées : la carte du dessous recule quand la suivante arrive */
    const cartes = $$('.carte')
    cartes.forEach((c, i) => {
      if (i === cartes.length - 1) return
      gsap.to(c, { scale: .92, filter: 'brightness(.9)', scrollTrigger: { trigger: cartes[i + 1], start: 'top 85%', end: 'top 20%', scrub: true } })
    })

    /* galerie horizontale épinglée */
    const piste = $('.tpl-piste')
    gsap.to(piste, {
      x: () => -(piste.scrollWidth - innerWidth), ease: 'none',
      scrollTrigger: { trigger: '.templates', pin: true, scrub: .6, end: () => '+=' + (piste.scrollWidth - innerWidth), invalidateOnRefresh: true },
    })
    $$('.tpl .mini').forEach(mn => gsap.from(mn, { y: 120, ease: 'none', scrollTrigger: { trigger: '.templates', start: 'top top', end: () => '+=' + (piste.scrollWidth - innerWidth), scrub: true } }))

    /* texte mot par mot */
    gsap.to('#manifeste .mot', { opacity: 1, stagger: .1, ease: 'none', scrollTrigger: { trigger: '.manifeste', start: 'top 70%', end: 'bottom 75%', scrub: true } })

    /* titres révélés */
    $$('.etapes>h2, .tarifs h2, .faq h2').forEach(h => gsap.from(h, { clipPath: 'inset(0 0 100% 0)', y: 40, duration: 1.1, ease: 'expo.out', scrollTrigger: { trigger: h, start: 'top 85%' } }))
    /* grand nom du pied qui glisse */
    gsap.from('.pied .geant', { xPercent: 18, ease: 'none', scrollTrigger: { trigger: '.pied', start: 'top bottom', end: 'bottom bottom', scrub: true } })

    /* les déclencheurs sont créés hors de l'ordre de la page : on les trie, puis on recalcule quand les images sont là */
    ScrollTrigger.sort()
    const images = $$('img').filter(i => !i.complete).map(i => new Promise(ok => { i.addEventListener('load', ok, { once: true }); i.addEventListener('error', ok, { once: true }) }))
    let actif = true
    nettoyages.push(() => { actif = false })
    Promise.all(images).then(() => { if (actif) { ScrollTrigger.sort(); ScrollTrigger.refresh() } })
  }, racine)

  return () => {
    nettoyages.forEach(f => f())
    ctx.revert()
    document.body.classList.remove('menu-ouvert')
  }
}
