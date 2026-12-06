import { Route, Routes } from 'react-router-dom'
import Accueil from './pages/Accueil.jsx'
import Creer from './pages/Creer.jsx'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Accueil />} />
      <Route path="/creer/*" element={<Creer />} />
    </Routes>
  )
}
