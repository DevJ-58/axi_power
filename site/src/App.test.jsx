import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from './App.jsx'

test("l'accueil mène à la création", async () => {
  render(<MemoryRouter><App /></MemoryRouter>)
  const liens = screen.getAllByRole('link', { name: /Envoyer mon document/ })
  expect(liens.length).toBeGreaterThanOrEqual(2)
  liens.forEach(l => expect(l).toHaveAttribute('href', '/creer'))
  expect(screen.getByRole('link', { name: 'Suivre ma commande', hidden: true })).toHaveAttribute('href', '/creer#suivi')
  expect(screen.queryByText(/maquette/i)).toBeNull()
})

test('la page de création ramène à l accueil par le logo', () => {
  render(<MemoryRouter initialEntries={['/creer']}><App /></MemoryRouter>)
  expect(screen.getByRole('link', { name: /accueil/ })).toHaveAttribute('href', '/')
})
