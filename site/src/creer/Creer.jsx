import { useEffect } from 'react'
import { Link, Route, Routes, useLocation } from 'react-router-dom'
import EcranAnalyse from './EcranAnalyse.jsx'
import EcranApercu from './EcranApercu.jsx'
import EcranEnvoi from './EcranEnvoi.jsx'
import EcranInfos from './EcranInfos.jsx'
import EcranPlan from './EcranPlan.jsx'
import EcranStyle from './EcranStyle.jsx'
import EcranSuivi from './EcranSuivi.jsx'
import './creer.css'

const ETAPES = ['Document', 'Informations', 'Style', 'Plan', 'Aperçu']

// Logo repris de design/maquette/parcours.html.
const Logo = () => (
  <svg className="logo" role="img" aria-label="axi_power" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 984 256"><path fill="#C8121F" fillRule="evenodd" transform="translate(0.00,0.00) scale(1.0)" d="M45.00,150.00 A75,75 0 1 0 195.00,150.00 A75,75 0 1 0 45.00,150.00 Z M82.00,150.00 A38,38 0 1 1 158.00,150.00 A38,38 0 1 1 82.00,150.00 Z"/><path fill="#C8121F" fillRule="evenodd" transform="translate(0.00,0.00) scale(1.0)" d="M180.00,76.00 H180.00 A17.0,17.0 0 0 1 197.00,93.00 V207.00 A17.0,17.0 0 0 1 180.00,224.00 H180.00 A17.0,17.0 0 0 1 163.00,207.00 V93.00 A17.0,17.0 0 0 1 180.00,76.00 Z"/><path fill="#C8121F" fillRule="evenodd" transform="translate(0.00,0.00) scale(1.0)" d="M106.00,147.00 A14,14 0 1 0 134.00,147.00 A14,14 0 1 0 106.00,147.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(268.00,113.00) scale(0.74)" d="M0.00,50.00 A50,50 0 1 0 100.00,50.00 A50,50 0 1 0 0.00,50.00 Z M24.00,50.00 A26,26 0 1 1 76.00,50.00 A26,26 0 1 1 24.00,50.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(268.00,113.00) scale(0.74)" d="M88.00,0.00 H88.00 A12.0,12.0 0 0 1 100.00,12.00 V88.00 A12.0,12.0 0 0 1 88.00,100.00 H88.00 A12.0,12.0 0 0 1 76.00,88.00 V12.00 A12.0,12.0 0 0 1 88.00,0.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(350.88,113.00) scale(0.74)" d="M0.00,0.00 L27.00,0.00 L92.00,100.00 L65.00,100.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(350.88,113.00) scale(0.74)" d="M92.00,0.00 L65.00,0.00 L0.00,100.00 L27.00,100.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(429.32,113.00) scale(0.74)" d="M12.00,0.00 H12.00 A12.0,12.0 0 0 1 24.00,12.00 V88.00 A12.0,12.0 0 0 1 12.00,100.00 H12.00 A12.0,12.0 0 0 1 0.00,88.00 V12.00 A12.0,12.0 0 0 1 12.00,0.00 Z"/><path fill="#C8121F" fillRule="evenodd" transform="translate(429.32,113.00) scale(0.74)" d="M-1.00,-32.00 A13,13 0 1 0 25.00,-32.00 A13,13 0 1 0 -1.00,-32.00 Z"/><path fill="#C8121F" fillRule="evenodd" transform="translate(454.48,113.00) scale(0.74)" d="M4.00,88.00 H68.00 A4,4 0 0 1 72.00,92.00 V106.00 A4,4 0 0 1 68.00,110.00 H4.00 A4,4 0 0 1 0.00,106.00 V92.00 A4,4 0 0 1 4.00,88.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(515.16,113.00) scale(0.74)" d="M12.00,0.00 H12.00 A12.0,12.0 0 0 1 24.00,12.00 V138.00 A12.0,12.0 0 0 1 12.00,150.00 H12.00 A12.0,12.0 0 0 1 0.00,138.00 V12.00 A12.0,12.0 0 0 1 12.00,0.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(515.16,113.00) scale(0.74)" d="M12.00,50.00 A50,50 0 1 0 112.00,50.00 A50,50 0 1 0 12.00,50.00 Z M36.00,50.00 A26,26 0 1 1 88.00,50.00 A26,26 0 1 1 36.00,50.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(608.40,113.00) scale(0.74)" d="M0.00,50.00 A50,50 0 1 0 100.00,50.00 A50,50 0 1 0 0.00,50.00 Z M24.00,50.00 A26,26 0 1 1 76.00,50.00 A26,26 0 1 1 24.00,50.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(689.80,113.00) scale(0.74)" d="M0.00,0.00 L24.00,0.00 L47.00,100.00 L23.00,100.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(689.80,113.00) scale(0.74)" d="M23.00,100.00 L47.00,100.00 L82.00,0.00 L58.00,0.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(689.80,113.00) scale(0.74)" d="M58.00,0.00 L82.00,0.00 L117.00,100.00 L93.00,100.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(689.80,113.00) scale(0.74)" d="M93.00,100.00 L117.00,100.00 L152.00,0.00 L128.00,0.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(809.68,113.00) scale(0.74)" d="M87.16,83.46 A50,50 0 1 1 99.24,58.68 L75.61,54.51 A26,26 0 1 0 69.32,67.40 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(809.68,113.00) scale(0.74)" d="M5.00,39.00 H95.00 A3,3 0 0 1 98.00,42.00 V54.00 A3,3 0 0 1 95.00,57.00 H5.00 A3,3 0 0 1 2.00,54.00 V42.00 A3,3 0 0 1 5.00,39.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(894.04,113.00) scale(0.74)" d="M12.00,0.00 H12.00 A12.0,12.0 0 0 1 24.00,12.00 V88.00 A12.0,12.0 0 0 1 12.00,100.00 H12.00 A12.0,12.0 0 0 1 0.00,88.00 V12.00 A12.0,12.0 0 0 1 12.00,0.00 Z"/><path fill="#141010" fillRule="evenodd" transform="translate(894.04,113.00) scale(0.74)" d="M12.00,50.00 A50,50 0 0 1 80.73,3.64 L71.74,25.89 A26,26 0 0 0 36.00,50.00 Z"/></svg>
)

function EnConstruction({ titre }) {
  return (
    <section className="ecran actif" aria-labelledby="t-suite">
      <div className="grille">
        <div>
          <h1 className="titre-ecran anton" id="t-suite">{titre}</h1>
          <p className="chapo">Étape suivante en construction.</p>
        </div>
      </div>
    </section>
  )
}

// La création de la soutenance : en-tête avec les étapes, puis l'écran de l'étape en cours.
export default function Creer() {
  const { pathname, hash } = useLocation()
  const suivi = hash === '#suivi'
  const pas = suivi ? 0 : pathname.endsWith('/informations') ? 2 : pathname.endsWith('/style') ? 3 : pathname.endsWith('/analyse') || pathname.endsWith('/plan') ? 4 : pathname.endsWith('/apercu') ? 5 : 1

  useEffect(() => { document.title = 'axi_power — créer ma soutenance' }, [])
  useEffect(() => { window.scrollTo?.(0, 0) }, [pathname]) // chaque étape commence en haut de la page

  return (
    <div className="site-parcours">
      <div className="scene">
        <div className="app">
          <header className="tete">
            <Link to="/" aria-label="axi_power, accueil"><Logo /></Link>
            {pas > 0 && (
              <ol className="etapes" aria-label="Étapes de la commande">
                {ETAPES.map((nom, i) => (
                  <li key={nom} className={i + 1 < pas ? 'fait' : i + 1 === pas ? 'ici' : undefined}
                    aria-current={i + 1 === pas ? 'step' : undefined}><b>{i + 1}</b><span>{nom}</span></li>
                ))}
              </ol>
            )}
            {!suivi && <Link className="aide retrouver" to="/creer#suivi" aria-label="Retrouver ma commande"><span className="long">Retrouver ma commande</span><span className="court">Ma commande</span></Link>}
            <a className="aide" href="https://wa.me/2250767998373" target="_blank" rel="noopener">Besoin d'aide ? WhatsApp</a>
          </header>
          {suivi ? <EcranSuivi /> : (
            <Routes>
              <Route index element={<EcranEnvoi />} />
              <Route path="informations" element={<EcranInfos />} />
              <Route path="style" element={<EcranStyle />} />
              <Route path="analyse" element={<EcranAnalyse />} />
              <Route path="plan" element={<EcranPlan />} />
              <Route path="apercu" element={<EcranApercu />} />
            </Routes>
          )}
        </div>
      </div>
    </div>
  )
}
