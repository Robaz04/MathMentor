import { createRoot } from 'react-dom/client'
import { createBrowserRouter, Link, Navigate, Outlet, RouterProvider, useLocation } from 'react-router-dom'
import { useEffect } from 'react'
import { Header, Icon } from './components/ui'
import { Home, Topics } from './pages/Start'
import { Learn } from './pages/Learn'
import { About, Summary } from './pages/Results'
import { AppProvider, useApp } from './state/app'
import '@fontsource-variable/geist'
import './styles.css'

function Layout() {
  const { pathname } = useLocation()
  const { notice, storageIssue } = useApp()
  useEffect(() => {
    const main = document.getElementById('main')
    if (main) { main.tabIndex = -1; main.focus({ preventScroll: true }) }
    window.scrollTo(0, 0)
    const title = main?.querySelector('h1')?.textContent
    document.title = pathname === '/' || !title ? 'MathMentor — Your math practice space' : `${title} | MathMentor`
  }, [pathname])
  return <>
    <a className="skip-link button primary" href="#main">Skip to content</a>
    <Header />
    {storageIssue && <div className="shell"><div className="notice error-banner mt-3" role="alert">Browser storage is unavailable. Changes may not survive refresh.</div></div>}
    <Outlet />
    <div className="toast-area" role="status">{notice && <div className="toast">{notice}</div>}</div>
  </>
}
function UserRequired() {
  return useApp().user ? <Outlet /> : <Navigate to="/" replace />
}
function NotFound() {
  return <main id="main" className="shell page"><p className="eyebrow">404</p><h1 className="mt-3">That page doesn’t exist.</h1><p className="muted mt-2">Head home to get back to your practice.</p><Link className="button primary mt-5" to="/"><Icon name="back" /> Go home</Link></main>
}
const router = createBrowserRouter([{ element: <Layout />, children: [
  { index: true, element: <Home /> },
  { path: 'about', element: <About /> },
  { element: <UserRequired />, children: [
    { path: 'topics', element: <Topics /> }, { path: 'learn', element: <Learn /> }, { path: 'summary', element: <Summary /> },
  ] },
  { path: '*', element: <NotFound /> },
] }])

createRoot(document.getElementById('root')!).render(<AppProvider><RouterProvider router={router} /></AppProvider>)
