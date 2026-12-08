import { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { demarrerAnimations } from './animations.js'
import './accueil.css'

// Balisage repris de design/maquette/accueil.html, textes inchangés.
export default function Accueil() {
  const racine = useRef(null)
  useEffect(() => {
    document.title = 'axi_power — ton mémoire devient ta soutenance'
    return demarrerAnimations(racine.current)
  }, [])
  return (
    <div className="site-accueil" ref={racine}>
      <header className="haut">
        <Link className="marque" to="/" aria-label="axi_power, accueil"><svg className="logo" role="img" aria-label="axi_power" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 984 256"><path fill="#FFFFFF" fillRule="evenodd" transform="translate(0.00,0.00) scale(1.0)" d="M45.00,150.00 A75,75 0 1 0 195.00,150.00 A75,75 0 1 0 45.00,150.00 Z M82.00,150.00 A38,38 0 1 1 158.00,150.00 A38,38 0 1 1 82.00,150.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(0.00,0.00) scale(1.0)" d="M180.00,76.00 H180.00 A17.0,17.0 0 0 1 197.00,93.00 V207.00 A17.0,17.0 0 0 1 180.00,224.00 H180.00 A17.0,17.0 0 0 1 163.00,207.00 V93.00 A17.0,17.0 0 0 1 180.00,76.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(0.00,0.00) scale(1.0)" d="M106.00,147.00 A14,14 0 1 0 134.00,147.00 A14,14 0 1 0 106.00,147.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(268.00,113.00) scale(0.74)" d="M0.00,50.00 A50,50 0 1 0 100.00,50.00 A50,50 0 1 0 0.00,50.00 Z M24.00,50.00 A26,26 0 1 1 76.00,50.00 A26,26 0 1 1 24.00,50.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(268.00,113.00) scale(0.74)" d="M88.00,0.00 H88.00 A12.0,12.0 0 0 1 100.00,12.00 V88.00 A12.0,12.0 0 0 1 88.00,100.00 H88.00 A12.0,12.0 0 0 1 76.00,88.00 V12.00 A12.0,12.0 0 0 1 88.00,0.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(350.88,113.00) scale(0.74)" d="M0.00,0.00 L27.00,0.00 L92.00,100.00 L65.00,100.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(350.88,113.00) scale(0.74)" d="M92.00,0.00 L65.00,0.00 L0.00,100.00 L27.00,100.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(429.32,113.00) scale(0.74)" d="M12.00,0.00 H12.00 A12.0,12.0 0 0 1 24.00,12.00 V88.00 A12.0,12.0 0 0 1 12.00,100.00 H12.00 A12.0,12.0 0 0 1 0.00,88.00 V12.00 A12.0,12.0 0 0 1 12.00,0.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(429.32,113.00) scale(0.74)" d="M-1.00,-32.00 A13,13 0 1 0 25.00,-32.00 A13,13 0 1 0 -1.00,-32.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(454.48,113.00) scale(0.74)" d="M4.00,88.00 H68.00 A4,4 0 0 1 72.00,92.00 V106.00 A4,4 0 0 1 68.00,110.00 H4.00 A4,4 0 0 1 0.00,106.00 V92.00 A4,4 0 0 1 4.00,88.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(515.16,113.00) scale(0.74)" d="M12.00,0.00 H12.00 A12.0,12.0 0 0 1 24.00,12.00 V138.00 A12.0,12.0 0 0 1 12.00,150.00 H12.00 A12.0,12.0 0 0 1 0.00,138.00 V12.00 A12.0,12.0 0 0 1 12.00,0.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(515.16,113.00) scale(0.74)" d="M12.00,50.00 A50,50 0 1 0 112.00,50.00 A50,50 0 1 0 12.00,50.00 Z M36.00,50.00 A26,26 0 1 1 88.00,50.00 A26,26 0 1 1 36.00,50.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(608.40,113.00) scale(0.74)" d="M0.00,50.00 A50,50 0 1 0 100.00,50.00 A50,50 0 1 0 0.00,50.00 Z M24.00,50.00 A26,26 0 1 1 76.00,50.00 A26,26 0 1 1 24.00,50.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(689.80,113.00) scale(0.74)" d="M0.00,0.00 L24.00,0.00 L47.00,100.00 L23.00,100.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(689.80,113.00) scale(0.74)" d="M23.00,100.00 L47.00,100.00 L82.00,0.00 L58.00,0.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(689.80,113.00) scale(0.74)" d="M58.00,0.00 L82.00,0.00 L117.00,100.00 L93.00,100.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(689.80,113.00) scale(0.74)" d="M93.00,100.00 L117.00,100.00 L152.00,0.00 L128.00,0.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(809.68,113.00) scale(0.74)" d="M87.16,83.46 A50,50 0 1 1 99.24,58.68 L75.61,54.51 A26,26 0 1 0 69.32,67.40 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(809.68,113.00) scale(0.74)" d="M5.00,39.00 H95.00 A3,3 0 0 1 98.00,42.00 V54.00 A3,3 0 0 1 95.00,57.00 H5.00 A3,3 0 0 1 2.00,54.00 V42.00 A3,3 0 0 1 5.00,39.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(894.04,113.00) scale(0.74)" d="M12.00,0.00 H12.00 A12.0,12.0 0 0 1 24.00,12.00 V88.00 A12.0,12.0 0 0 1 12.00,100.00 H12.00 A12.0,12.0 0 0 1 0.00,88.00 V12.00 A12.0,12.0 0 0 1 12.00,0.00 Z"/><path fill="#FFFFFF" fillRule="evenodd" transform="translate(894.04,113.00) scale(0.74)" d="M12.00,50.00 A50,50 0 0 1 80.73,3.64 L71.74,25.89 A26,26 0 0 0 36.00,50.00 Z"/></svg></Link>
        <div className="haut-droite">
          <Link className="retrouver" to="/creer#suivi">Retrouver ma commande</Link>
          <button className="burger" aria-label="Ouvrir le menu" aria-expanded="false"><span className="l1"></span><span className="l2"></span></button>
        </div>
      </header>

      <div className="menu" aria-hidden="true">
        <div className="m-volet m-gauche">
          <nav aria-label="Menu principal"><ul>
            <li><Link to="/creer" data-apercu="r03">Créer ma soutenance</Link></li>
            <li><a href="#templates" data-apercu="b04">Templates</a></li>
            <li><a href="#tarifs" data-apercu="r06">Tarifs</a></li>
            <li><Link to="/creer#suivi" data-apercu="r14">Suivre ma commande</Link></li>
            <li><a href="https://wa.me/2250767998373" target="_blank" rel="noopener" data-apercu="r27">Contact</a></li>
          </ul></nav>
          <div className="m-pied">
            <p className="serif">Une question avant de te lancer ? On répond sur WhatsApp dans la journée.</p>
            <a className="bouton" href="https://wa.me/2250767998373" target="_blank" rel="noopener"><span className="pt"></span>Écrire sur WhatsApp</a>
          </div>
        </div>
        <div className="m-volet m-droite" aria-hidden="true">
          <img className="m-soie" src="/medias/soie_rouge.jpg" alt="" />
          <div className="m-apercu"><img src="/medias/r03.jpg" alt="" /></div>
          <img className="m-objet" src="/medias/a_trois_quarts.png" alt="" />
        </div>
      </div>

      <main>
      {/* ACCUEIL : le « a » au centre, les diapos en orbite ; en défilant, on plonge dans l'anneau */}
      <section className="accueil" aria-label="Accueil">
        <div className="h-cadre">
          <div className="fond-heros" aria-hidden="true"><img className="soie-claire" src="/medias/soie_claire.jpg" alt="" /><span className="halo"></span></div>
          <div className="monde" aria-hidden="true"><img src="/medias/soie_rouge.jpg" alt="" /><span className="lueur"></span></div>
          <h1 className="h-titre anton"><span className="ligne"><span>Ton mémoire devient</span></span><span className="ligne"><span className="rouge">ta soutenance.</span></span></h1>
          <div className="orbite" aria-hidden="true"><div className="carte-o"><img src="/medias/r03.jpg" alt="" /></div><div className="carte-o"><img src="/medias/r05.jpg" alt="" /></div><div className="carte-o"><img src="/medias/r06.jpg" alt="" /></div><div className="carte-o"><img src="/medias/r11.jpg" alt="" /></div><div className="carte-o"><img src="/medias/r14.jpg" alt="" /></div><div className="carte-o"><img src="/medias/r18.jpg" alt="" /></div><div className="carte-o"><img src="/medias/r24.jpg" alt="" /></div></div>
          <img className="porte" src="/medias/a_face_vide.png" alt="" aria-hidden="true" />
          <img className="point" src="/medias/sphere.png" alt="" aria-hidden="true" />
          <div className="h-bas">
            <p className="sous serif">Tu envoies ton document, on en tire un PowerPoint prêt à présenter. Sans rien inventer.</p>
            <div className="h-cta">
              <Link className="bouton magnetique" to="/creer"><span className="pt"></span>Envoyer mon document</Link>
              <p className="note">Word ou PDF, jusqu'à 200 pages. À partir de 3 000 F, payé après l'aperçu.</p>
            </div>
          </div>
          <p className="h-plonge" aria-hidden="true">Fais défiler pour plonger<i></i></p>
        </div>
      </section>

      {/* SIGNATURE */}
      <section className="signature" id="demo">
        <div className="sig-cadre"><div className="fond-soie" aria-hidden="true"><img src="/medias/soie_rouge.jpg" alt="" /></div>
          <div className="sig-texte">
            <h2 className="anton">Regarde ton document se déplier<span className="serif">en diapositives, page après page.</span></h2>
            <div className="etats">
              <p className="etat"><b>1. Lecture</b>On lit chaque titre, chaque tableau, chaque chiffre de ton document.</p>
              <p className="etat"><b>2. Sources</b>Chaque idée garde la page d'où elle vient. Rien n'est ajouté.</p>
              <p className="etat"><b>3. Mise en scène</b>Les parties deviennent des diapos, avec transitions et animations.</p>
            </div>
          </div>
          <div className="sig-scene">
            <div className="page sig-page">
              <div className="scan"></div>
              <div className="bloc b1"><div className="t" style={{width: '72%'}}></div><span className="src">titre, p. 1</span></div>
              <div className="bloc b2"><div className="l"></div><div className="l"></div><div className="l" style={{width: '80%'}}></div><span className="src">problème, p. 4</span></div>
              <div className="bloc b3"><div className="tab"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div><span className="src">tableau, p. 12</span></div>
              <div className="bloc b4"><div className="l"></div><div className="l" style={{width: '66%'}}></div><span className="src">chiffre, p. 18</span></div>
              <div className="bloc b5"><div className="l" style={{width: '90%'}}></div><div className="l"></div><div className="l" style={{width: '50%'}}></div><span className="src">conclusion, p. 31</span></div>
            </div>
            <div className="sig-diapo"><img src="/medias/r05.jpg" alt="" /></div>
            <div className="sig-diapo"><img src="/medias/r06.jpg" alt="" /></div>
            <div className="sig-diapo"><img src="/medias/r11.jpg" alt="" /></div>
            <div className="sig-diapo"><img src="/medias/r14.jpg" alt="" /></div>
            <div className="sig-diapo"><img src="/medias/r18.jpg" alt="" /></div>
            <div className="sig-diapo"><img src="/medias/r27.jpg" alt="" /></div>
            <div className="compteur"><b>29</b>diapos tirées d'un seul document</div>
          </div>
        </div>
      </section>

      {/* PORTAIL 2 : entrer dans la diapo */}
      <section className="portail p-diapo" aria-hidden="true">
        <div className="p-cadre">
          <div className="fond-soie"><img src="/medias/soie_rouge.jpg" alt="" /></div>
          <p className="p-texte anton">Et maintenant,<br />entre dans ta soutenance</p>
          <div className="ecran"><img src="/medias/r14.jpg" alt="" /><span className="voile-rose"></span></div>
        </div>
      </section>

      {/* ÉTAPES */}
      <section className="etapes" id="etapes">
        <img className="anneau-fond" src="/medias/anneau_fin.png" alt="" aria-hidden="true" />
        <h2 className="anton">Quatre étapes<span className="serif">et tu gardes la main sur chacune.</span></h2>
        <article className="carte">
          <div className="num">1</div>
          <div><h3>Envoie ton document</h3><p>Ton mémoire, ton rapport de stage ou ton exposé, en Word ou en PDF. Ajoute ton nom, ton école et la durée de ta soutenance.</p></div>
          <div className="vis"><div className="page" style={{position: 'relative', width: '46%', transform: 'rotate(-5deg)'}}><div className="t"></div><div className="l"></div><div className="l"></div><div className="l" style={{width: '70%'}}></div></div></div>
        </article>
        <article className="carte">
          <div className="num">2</div>
          <div><h3>Vérifie le plan</h3><p>On te propose un plan diapo par diapo. Tu modifies, tu supprimes, tu réordonnes. Si une partie est introuvable dans ton document, on te le dit.</p></div>
          <div className="vis"><div className="plan-mini"><div>Introduction <span>p. 2</span></div><div>Le problème <span>p. 4</span></div><div>Résultats <span>p. 18</span></div><div className="manque">Perspectives <span style={{color: 'inherit'}}>absente du document</span></div></div></div>
        </article>
        <article className="carte">
          <div className="num">3</div>
          <div><h3>Regarde l'aperçu</h3><p>Toutes tes diapos en images, avant de payer. Deux nouvelles versions gratuites si quelque chose ne te plaît pas.</p></div>
          <div className="vis" style={{padding: '0'}}><img src="/medias/r16.jpg" alt="" style={{width: '100%', height: '100%', objectFit: 'cover'}} /><span className="filigrane">APERÇU</span></div>
        </article>
        <article className="carte sombre">
          <div className="num">4</div>
          <div><h3>Paie et télécharge</h3><p>Wave, Orange Money, MTN ou carte. Tu reçois le PowerPoint modifiable, tes notes d'orateur et les questions probables du jury.</p></div>
          <div className="vis" style={{background: '#2a2222'}}><div className="paie"><span>Wave</span><span>Orange Money</span><span>MTN</span><span>Carte</span></div></div>
        </article>
      </section>

      <svg className="vague" viewBox="0 0 1440 120" preserveAspectRatio="none" aria-hidden="true" style={{background: 'var(--rose)'}}><path id="vague2" fill="#FFFFFF" d="M0,60 C240,0 480,120 720,60 C960,0 1200,120 1440,60 L1440,120 L0,120 Z"/></svg>

      {/* TEMPLATES */}
      <section className="templates" id="templates">
        <div className="tpl-piste">
          <div className="tpl-intro">
            <h2 className="anton">Trois styles</h2>
            <p>Chaque template change de palette sans perdre sa mise en page. Les transitions Morph se jouent dans ton PowerPoint, le jour de ta soutenance.</p>
          </div>
          <div className="tpl">
            <div className="cadre"><img src="/medias/d04.jpg" alt="Diapo du template Sève" /></div>
            <div className="mini"><img src="/medias/d15.jpg" alt="" /><img src="/medias/d19.jpg" alt="" /></div>
            <h3>Sève <small>clair, végétal, objets en verre</small></h3>
            <div className="nuancier"><i style={{background: '#fff'}}></i><i style={{background: '#0A9D52'}}></i><i style={{background: '#06331D'}}></i></div>
          </div>
          <div className="tpl">
            <div className="cadre"><img src="/medias/r24.jpg" alt="Diapo du template Monolithe" /></div>
            <div className="mini"><img src="/medias/r15.jpg" alt="" /><img src="/medias/r19.jpg" alt="" /></div>
            <h3>Monolithe <small>rouge et noir, contraste fort</small></h3>
            <div className="nuancier"><i style={{background: '#141010'}}></i><i style={{background: '#C8121F'}}></i><i style={{background: '#fff'}}></i></div>
          </div>
          <div className="tpl">
            <div className="cadre"><img src="/medias/b04.jpg" alt="Diapo du template Orbite" /></div>
            <div className="mini"><img src="/medias/b15.jpg" alt="" /><img src="/medias/b19.jpg" alt="" /></div>
            <h3>Orbite <small>bleu nuit, calme</small></h3>
            <div className="nuancier"><i style={{background: '#fff'}}></i><i style={{background: '#2F4BD8'}}></i><i style={{background: '#0E1630'}}></i></div>
          </div>
        </div>
      </section>

      {/* MANIFESTE */}
      <section className="manifeste"><div className="fond-soie" aria-hidden="true"><img src="/medias/soie_rouge.jpg" alt="" /></div>
        <p id="manifeste"><span className="mot">Ton</span> <span className="mot">jury</span> <span className="mot">connaît</span> <span className="mot">ton</span> <span className="mot">sujet</span> <span className="mot">mieux</span> <span className="mot">que</span> <span className="mot">personne.</span> <span className="mot">Alors</span> <span className="mot">on</span> <span className="mot">n'invente</span> <span className="mot rouge">aucun</span> <span className="mot rouge">chiffre,</span> <span className="mot rouge">aucun</span> <span className="mot rouge">nom,</span> <span className="mot rouge">aucun</span> <span className="mot rouge">fait.</span> <span className="mot">Si</span> <span className="mot">ton</span> <span className="mot">document</span> <span className="mot">ne</span> <span className="mot">dit</span> <span className="mot">rien</span> <span className="mot">sur</span> <span className="mot">une</span> <span className="mot">partie,</span> <span className="mot">la</span> <span className="mot">diapo</span> <span className="mot">te</span> <span className="mot">le</span> <span className="mot">signale</span> <span className="mot">au</span> <span className="mot">lieu</span> <span className="mot">de</span> <span className="mot">la</span> <span className="mot">remplir.</span></p>
        <p className="signe serif">Ta soutenance reste la tienne.</p>
      </section>

      {/* TARIFS */}
      <section className="tarifs" id="tarifs"><img className="flotte t1" src="/medias/sphere.png" alt="" aria-hidden="true" /><img className="flotte t2" src="/medias/anneau.png" alt="" aria-hidden="true" />
        <h2 className="anton">Un prix<span className="serif">selon la taille de ton document, affiché avant l'analyse.</span></h2>
        <div>
          <div className="ligne-prix"><span>1 à 20 pages</span><b>3 000<small>F</small></b></div>
          <div className="ligne-prix"><span>21 à 50 pages</span><b>5 000<small>F</small></b></div>
          <div className="ligne-prix"><span>51 à 100 pages</span><b>8 000<small>F</small></b></div>
          <div className="ligne-prix"><span>101 à 200 pages</span><b>12 000<small>F</small></b></div>
          <div className="plus">
            <div><b>−10 %</b>avec le code d'un ami. Il gagne 500 F pour sa prochaine commande.</div>
            <div><b>48 h</b>Une retouche à la main par notre équipe, à partir de 3 000 F.</div>
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section className="faq">
        <h2 className="anton">Questions</h2>
        <div>
          <details><summary>Et si mon document est un PDF scanné ?</summary><p>On ne peut pas encore lire un PDF scanné : il est refusé avec un message, avant tout paiement. Envoie plutôt le fichier Word d'origine.</p></details>
          <details><summary>Est-ce que je peux modifier les diapos après ?</summary><p>Oui. Tout est modifiable dans PowerPoint : textes, tableaux et graphiques.</p></details>
          <details><summary>Que devient mon document ?</summary><p>Il reste privé et il est supprimé automatiquement après 7 jours.</p></details>
          <details><summary>Je n'ai pas fini, je peux reprendre plus tard ?</summary><p>Oui, pendant 7 jours, avec ton code de suivi et ton numéro WhatsApp.</p></details>
        </div>
      </section>
      {/* PORTAIL 3 : le point rouge avale l'écran */}
      <section className="portail p-point" aria-hidden="true">
        <div className="p-cadre">
          <p className="p-texte anton">Prêt ?</p>
          <span className="disque"></span>
          <img className="bille" src="/medias/sphere.png" alt="" />
        </div>
      </section>
      </main>

      <footer className="pied">
        <div className="appel">
          <p className="serif">Ta soutenance approche ? Commence par envoyer ton document.</p>
          <Link className="bouton noir magnetique" to="/creer"><span className="pt"></span>Envoyer mon document</Link>
        </div>
        <div className="geant" aria-hidden="true">axi_power</div>
        <div className="liens"><a href="#">Conditions</a><a href="#">Confidentialité</a><a href="#">Remboursement</a><a href="https://wa.me/2250767998373" target="_blank" rel="noopener">Contact</a></div>
      </footer>
    </div>
  )
}
