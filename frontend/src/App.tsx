import { BrowserRouter, Outlet, Route, Routes } from 'react-router-dom'
import { Header } from './components/Header'
import { ToastProvider } from './components/Toast'
import About from './pages/About'
import Home from './pages/Home'
import Learn from './pages/Learn'
import NotFound from './pages/NotFound'
import Summary from './pages/Summary'
import Topics from './pages/Topics'
import { RequireActiveSession, RequireResult, RequireUser } from './routes/guards'
import { HealthProvider } from './state/health'
import { SessionProvider } from './state/session'

function Layout() {
  return (
    <div className="min-h-dvh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[70] focus:rounded-lg focus:bg-primary focus:px-3 focus:py-2 focus:text-on-primary"
      >
        Skip to content
      </a>
      <Header />
      <main id="main">
        <Outlet />
      </main>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <HealthProvider>
          <SessionProvider>
            <Routes>
              <Route element={<Layout />}>
                <Route path="/" element={<Home />} />
                <Route path="/topics" element={<RequireUser><Topics /></RequireUser>} />
                <Route path="/learn" element={<RequireActiveSession><Learn /></RequireActiveSession>} />
                <Route path="/summary" element={<RequireResult><Summary /></RequireResult>} />
                <Route path="/about" element={<About />} />
                <Route path="*" element={<NotFound />} />
              </Route>
            </Routes>
          </SessionProvider>
        </HealthProvider>
      </ToastProvider>
    </BrowserRouter>
  )
}
