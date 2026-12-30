import { SyncSettings } from './pages/Sync'
import CommerceHistory from './pages/CommerceHistory'
import { readRun } from './services/commerce'
import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Profile, Users } from './pages/Accounts'
import { api, restore as validate, allowed, demoMode, user } from './services/auth'
import { pages } from './routes/navigation'
import Login from './pages/Login'
import Content from './pages/Content'
import AppLayout from './layouts/AppLayout'
import CommerceImport from './pages/CommerceImport'
import CommerceResults from './pages/CommerceResults'
import CommerceOpportunity from './pages/CommerceOpportunity'
import type { Feedback } from './pages/CommerceOpportunity'
import type { CommerceRun } from './types/commerce'
import './App.css'
import './Commerce.css'
import './v05.css'

export default function App() {
  const [active, setActive] = useState(false)
  const [run, setRun] = useState<CommerceRun | null>(null)
  const [feedback, setFeedback] = useState<Record<string, Feedback>>({})
  const [restore] = useState(() => !demoMode && sessionStorage.getItem('commerce.id'))
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {

    let mounted = true
    validate().then(async ok => {
      if (!mounted) return
      setActive(ok)
      if (restore && user?.full) {
        const value = await readRun(restore)
        if (mounted) setRun(value)
      }
    }).catch(e => {
      if (mounted) setError(e.message)
    }).finally(() => {
      if (mounted) setLoading(false)
    })
    return () => { mounted = false }
  }, [restore])
  useEffect(()=>{
    if(!active || demoMode)return
    const verify=()=>{void api('/auth/me').catch(()=>undefined)}
    const timer=window.setInterval(verify,60000)
    window.addEventListener('focus',verify)
    return ()=>{clearInterval(timer);window.removeEventListener('focus',verify)}
  },[active])
  function loadRun(next: CommerceRun) {
    setError('')
    if (next.mode === 'fichier' && !next.report.rejet) sessionStorage.setItem('commerce.id', next.id)
    else sessionStorage.removeItem('commerce.id')
    setRun(next)
    setFeedback({})
  }
  async function logout() {
    try {
      if (user) await api('/auth/logout',{})
      sessionStorage.removeItem('commerce.id')
      sessionStorage.removeItem('probita.demo')
      location.replace('/connexion')
    } catch { setError('Déconnexion non confirmée. Réessayez.') }
  }
  if (loading) return <p role="status">Récupération du rapport…</p>
  return <BrowserRouter><Routes>
    <Route path="/connexion" element={active ? <Navigate to="/" replace/> : <Login/>}/>
    <Route element={active ? <AppLayout logout={logout} error={error}/> : <Navigate to="/connexion" replace/>}>
      {pages.filter(p=>allowed(p.path)).map(page => {
        let element = <Content page={page}/>
        if (page.path === '/utilisateurs') element = <Users/>
        if (user && ['/', '/profil'].includes(page.path)) element = <Profile home={page.path==='/'}/>
        if (user && ['/isc','/plan','/recommandations','/rapports'].includes(page.path)) element = <article className="card">{page.path==='/rapports'?'Exportez les rapports depuis les résultats Commerce.':'Module stratégique en attente d’intégration.'}</article>
        if (page.path === '/parametres') element = <SyncSettings/>
        if (page.path === '/historique') element = <CommerceHistory onRun={loadRun}/>
        if (page.path === '/importation') element = <CommerceImport run={run} onRun={loadRun}/>
        if (page.path === '/resultat' || page.path === '/opportunites') {
          element = <CommerceResults key={page.path + run?.id} run={run} opportunities={page.path === '/opportunites'}/>
        }
        return <Route key={page.path} path={page.path} element={element}/>
      })}
      {allowed("/opportunites") && <Route path="/opportunites/:runId/:position" element={<CommerceOpportunity onRun={loadRun} run={run} feedback={feedback}
        onFeedback={(key, value) => setFeedback(previous => ({ ...previous, [key]: value }))}/>}/>}
    </Route>
    <Route path="*" element={<Navigate to="/" replace/>}/>
  </Routes></BrowserRouter>
}
