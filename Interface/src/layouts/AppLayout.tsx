import { useState } from 'react'
import { NavLink, Outlet, useLocation, matchPath } from 'react-router-dom'
import { Building2, Info, LogOut, PanelLeft, UserRound } from 'lucide-react'
import { SyncHeader } from '../pages/Sync'
import Brand from '../components/Brand'
import { groups, pages } from '../routes/navigation'
import { user,allowed } from '../services/auth'
import { api } from '../services/api'

export default function AppLayout({ logout, error }: { logout: () => void; error: string }) {
  const [compact, toggle] = useState(()=>window.innerWidth < 900)
  const { pathname } = useLocation()
  return <div className={compact?'shell compact':'shell'}>
    {!compact && <button className="shade" aria-label="Fermer le menu" onClick={()=>toggle(true)}/>}
    <aside className="sidebar">
      <Brand/>
      <nav>{groups.map(group=><section key={group.title}>
        <h3>{group.title}</h3>
        {group.items.filter(p=>allowed(p.path)).map(({path,label,icon:Icon})=><NavLink key={path} to={path} title={label} aria-label={label}
          onClick={()=>{if(window.innerWidth<900) toggle(true)}}>
          <Icon/><span>{label}</span>
        </NavLink>)}
      </section>)}</nav>
      <button onClick={logout} title="Déconnexion" aria-label="Déconnexion"><LogOut/><span>Déconnexion</span></button>
    </aside>
    <header>
      <button aria-expanded={!compact} aria-label="Menu de navigation" onClick={()=>toggle(!compact)}><PanelLeft/></button>
      <h1>{matchPath('/opportunites/:runId/:position', pathname) ? 'Fiche opportunité' : pages.find(p=>matchPath(p.path,pathname))?.label}</h1>
      {user?.full && <SyncHeader/>}
      <div><Building2/>{user?.company ?? api.dashboard().company.name}</div>
      <div><UserRound/>{user ? user.name+' · '+user.role : 'Mode démonstration'}</div>
    </header>
    <main className="workspace">{error && <p role="alert" className="commerce-error">{error}</p>}<Outlet/></main>
    <footer className="doctrine"><Info/><span><b>Doctrine</b> Un signal n'est pas une garantie de gain — Potentiels = bornes maximales, non cumulables. La décision reste humaine.</span></footer>
  </div>
}

