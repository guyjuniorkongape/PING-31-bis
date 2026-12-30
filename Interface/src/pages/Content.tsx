import { Link } from 'react-router-dom'
import { ArrowUpRight, Grid2X2 } from 'lucide-react'
import { pages } from '../routes/navigation'
import { api } from '../services/api'

export default function Content({page}: {page: typeof pages[number]}) {
  const { company, recommendations, actions, focus } = api.dashboard()
  const profile = <dl className="card">
    {Object.entries({Entreprise:company.name, Taille:company.size, Secteur:company.sector, "Chiffre d’affaires":company.revenue, Effectif:company.employees}).map(([key,value])=>
      <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}
  </dl>
  function body() {
    switch(page.path) {
      case '/': return <>
        <h2>Vue d’ensemble</h2>{profile}
        <h3>Accès rapides</h3>
        <div className="grid">{pages.filter(p=>['/importation','/resultat','/opportunites','/recommandations','/plan','/rapports'].includes(p.path)).map(p=>
          <Link className="card" to={p.path} key={p.path}><ArrowUpRight/><p.icon/><h3>{p.label}</h3><p>{p.hint}</p></Link>)}</div>
      </>
      case '/profil': return <><h2>Informations de l’entreprise</h2>{profile}</>
      case '/recommandations': return <>
        <h2>{focus}</h2><p>Axe stratégique · Taille de l’entreprise : {company.size}</p>
        {recommendations.map(r=><article className="card" key={r.title}>
          <strong>Priorité : {r.priority}</strong><h3>{r.title}</h3><p>{r.reason}</p>Signal commercial : {r.signal}
        </article>)}
      </>
      case '/plan': return <>
        <h2>Classement des actions</h2>
        <div className="card table"><table>
          <thead><tr>{['Rang','Action','Priorité','Impact attendu','Difficulté'].map(h=><th key={h}>{h}</th>)}</tr></thead>
          <tbody>{actions.map(a=><tr key={a.rank}><td>{a.rank}</td><td>{a.title}</td><td>{a.priority}</td><td>{a.impact}</td><td>{a.effort}</td></tr>)}</tbody>
        </table></div>
        <article className="card"><Grid2X2/><h3>Matrice impact / effort</h3><p>Visualisation à venir</p></article>
      </>
      default: return <article className="card"><page.icon/><h2>{page.label}</h2><p>{page.hint}</p><strong>Fonctionnalité à venir</strong></article>
    }
  }
  return <><small>Démonstration · Données fictives</small>{body()}</>
}
