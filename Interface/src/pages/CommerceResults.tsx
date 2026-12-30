import {allowed} from '../services/auth'
import {readRun} from '../services/commerce'
import { Storage } from './Sync'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { exportCommerceCsv } from '../services/commerceExport'
import type { CommerceReport, CommerceRun } from '../types/commerce'

import { date, money, number, ruleName, score } from './commerceLabels'

export function CommerceOrigin({ run }: { run: CommerceRun }) {
  return <><p className="commerce-origin">{run.mode === 'demonstration'
    ? 'Mode démonstration · Jeu de recette synthétique'
    : 'Analyse réelle · Fichier importé'}</p>
    {run.mode === 'fichier' && !run.report.rejet && <Storage id={run.id}/>}</>
}

export function QualitySummary({ report }: { report: CommerceReport }) {
  if (report.rejet) return <div className="commerce-error" role="alert">
    <strong>Fichier rejeté</strong>
    {report.motifs.length ? <ul>{report.motifs.map((reason, index) => <li key={index}>{reason}</li>)}</ul> : <p>Motif non renseigné.</p>}
  </div>
  return <>
    <Metrics items={[
      ['Score qualité des données (DQ)', score(report.dq, ' %')],
      ['Lignes analysées', number.format(report.lignes)],
      ['Lignes valides', number.format(report.lignes_valides)],
      ['Lignes exclues', number.format(report.lignes - report.lignes_valides)],
    ]}/>
    <details className="commerce-disclosure">
      <summary>Motifs d’exclusion</summary>
      {report.exclusions.length ? <div className="table"><table>
        <thead><tr><th>Ligne de vente</th><th>Motif</th></tr></thead>
        <tbody>{report.exclusions.map((item, index) => <tr key={index}><td>{item.ligne}</td><td>{item.motif}</td></tr>)}</tbody>
      </table></div> : <p>Aucune exclusion signalée.</p>}
    </details>
  </>
}

export function Metrics({ items }: { items: [string, string][] }) {
  return <dl className="commerce-metrics">{items.map(([label, value]) => <div key={label}>
    <dt>{label}</dt><dd>{value}</dd>
  </div>)}</dl>
}

type Sort = 'potential' | 'confidence' | 'rule'
function sortValue(value: string): Sort {
  return value === 'confidence' || value === 'rule' ? value : 'potential'
}

export default function CommerceResults({ run, opportunities = false }: { run: CommerceRun | null; opportunities?: boolean }) {
  const [status,setStatus]=useState('')
  const [opinion,setOpinion]=useState('')
  const [query, setQuery] = useState('')
  const [rule, setRule] = useState('')
  const [sort, setSort] = useState<Sort>('potential')
  const [confidence, setConfidence] = useState('')
  const title = opportunities ? 'Opportunités commerciales' : 'Aperçu des résultats — Module Commerce'
  if (!run) return <section className="commerce"><h2>{title}</h2><article className="card">
    <p>Aucun rapport chargé pour cette session.</p> {allowed('/importation')?<Link className="commerce-button" to="/importation">Accéder à l’importation</Link>:<Link className="commerce-button" to="/historique">Ouvrir un rapport</Link>}
  </article></section>
  const current=run
  async function download(kind:'signaux'|'rapport_qualite'){
    try {
      const fresh=current.mode==='fichier'?await readRun(current.id):current
      exportCommerceCsv(fresh,kind)
    } catch {window.alert('Export indisponible. Vérifiez la connexion et les droits.')}
  }
  const { report } = run
  if (report.rejet) return <section className="commerce"><h2>{title}</h2><article className="card">
    <CommerceOrigin run={run}/><h3>{report.fichier}</h3><QualitySummary report={report}/>
    <Link className="commerce-button" to="/importation">Retour à l’importation</Link>
  </article></section>
  const term = query.trim().toLocaleLowerCase('fr')
  const counts = Object.entries(report.par_regle).sort(([a], [b]) => a.localeCompare(b))
  const maxCount = Math.max(1, ...counts.map(([, item]) => item.nb))
  const confidences = [...new Set(report.signaux.map(signal => signal.confiance))].sort((a, b) => b - a)
  const signals = report.signaux.map((signal, index) => ({ signal, index }))
    .filter(({ signal }) => (!rule || signal.regle === rule)
      && (!status || (signal.statut||'Non renseigné')===status)
      && (!opinion || (signal.avis||'Sans avis')===opinion)
      && (!confidence || signal.confiance === Number(confidence))
      && [signal.regle, ruleName(signal.regle), signal.perimetre, signal.detail].some(value =>
        value.toLocaleLowerCase('fr').includes(term)))
    .sort(({ signal: a }, { signal: b }) => {
      if (sort === 'confidence') return b.confiance - a.confiance
      if (sort === 'rule') return a.regle.localeCompare(b.regle)
      if (a.potentiel === b.potentiel) return 0
      if (a.potentiel === null) return 1
      if (b.potentiel === null) return -1
      return b.potentiel - a.potentiel
    })

  return <section className="commerce">
    <CommerceOrigin run={run}/>
    <h2>{title}</h2>
    <article className="card">
      <h3>{report.fichier}</h3>
      <p>Période analysée · {report.periode
        ? date.formatRange(new Date(report.periode.debut), new Date(report.periode.fin)) : 'Non renseignée'}</p>
      {!opportunities && <QualitySummary report={report}/>}
      <Metrics items={[
        ['Signaux détectés', number.format(report.signaux.length)],
        ['Confiance globale', score(report.confiance_globale, ' / 100')],
      ]}/>
      <div className="commerce-controls">
        <button className="commerce-button secondary" onClick={() => void download('signaux')}>Exporter les signaux (CSV)</button>
        <button className="commerce-button secondary" onClick={() => void download('rapport_qualite')}>Exporter le rapport qualité (CSV)</button>
      </div>
    </article>
    <div className="commerce-results">
      <article className="card">
        <h3>Signaux commerciaux</h3>
        <div className="commerce-controls">
          <label>Rechercher<input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Règle, client, produit…"/></label>
          <label>Règle<select value={rule} onChange={event => setRule(event.target.value)}>
            <option value="">Toutes</option>
            {counts.map(([code]) => <option key={code} value={code}>{code} · {ruleName(code)}</option>)}
          </select></label>
          <label>Confiance<select value={confidence} onChange={event => setConfidence(event.target.value)}>
            <option value="">Toutes</option>
            {confidences.map(value => <option key={value} value={value}>{score(value, ' / 100')}</option>)}
          </select></label>
          <label>Statut<select value={status} onChange={e=>setStatus(e.target.value)}><option value="">Tous</option>{['À traiter','En cours','Traitée','Écartée','Non renseigné'].map(x=><option key={x}>{x}</option>)}</select></label>
          <label>Avis<select value={opinion} onChange={e=>setOpinion(e.target.value)}><option value="">Tous</option><option>Pertinent</option><option>Peu pertinent</option><option>Sans avis</option></select></label>
          <label>Trier par<select value={sort} onChange={event => setSort(sortValue(event.target.value))}>
            <option value="potential">Potentiel décroissant</option>
            <option value="confidence">Confiance décroissante</option>
            <option value="rule">Code de règle</option>
          </select></label>
        </div>
        <p role="status">{signals.length} {signals.length === 1 ? 'signal affiché' : 'signaux affichés'} sur {report.signaux.length}</p>
        {signals.length ? <div className="table commerce-signal-table"><table>
          <thead><tr><th>Règle</th><th>Périmètre</th><th>Potentiel maximal</th><th>Confiance</th><th>Suivi</th><th>Détail</th></tr></thead>
          <tbody>{signals.map(({ signal, index }) => <tr key={index}>
            <td><span className="commerce-code">{signal.regle}</span><br/>{ruleName(signal.regle)}</td>
            <td><Link className="commerce-link" to={`/opportunites/${run.id}/${index + 1}`}>{signal.perimetre}</Link></td>
            <td>{money(signal.potentiel)}</td><td>{score(signal.confiance, ' / 100')}</td>
            <td>{signal.statut||'—'}<br/>{signal.avis||'Sans avis'}</td><td><Link className="commerce-link" to={`/opportunites/${run.id}/${index + 1}`}>Détail</Link></td>
          </tr>)}</tbody>
        </table></div> : <p>{report.signaux.length ? 'Aucun signal ne correspond aux filtres.' : 'Aucun signal détecté.'}</p>}
      </article>
      <aside className="card">
        <h3>Signaux par règle</h3>
        {counts.length ? <ul className="commerce-chart">{counts.map(([code, value]) => <li key={code}>
          <span>{ruleName(code)}</span><strong>{value.nb}</strong>
          <div className="commerce-bar" aria-hidden="true"><div style={{ width: `${100 * value.nb / maxCount}%` }}/></div>
        </li>)}</ul> : <p>Aucune catégorie à afficher.</p>}
      </aside>
    </div>
    <article className="card">
      <h3>Données non analysables</h3>
      {report.non_analysables.length ? <div className="table"><table>
        <thead><tr><th>Règle</th><th>Périmètre</th><th>Motif</th><th>Détail</th></tr></thead>
        <tbody>{report.non_analysables.map((item, index) => <tr key={index}>
          <td>{item.regle}</td><td>{item.perimetre}</td><td>{item.analyse}</td><td>{item.detail || 'Non renseigné'}</td>
        </tr>)}</tbody>
      </table></div> : <p>Aucun cas non analysable signalé par le moteur.</p>}
    </article>
  </section>
}
