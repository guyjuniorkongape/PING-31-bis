import { useState } from 'react'
import { refresh } from '../services/sync'
import { readRun,saveReview } from '../services/commerce'
import { Link, useParams } from 'react-router-dom'
import { Printer } from 'lucide-react'
import type { CommerceRun } from '../types/commerce'
import { CommerceOrigin, Metrics } from './CommerceResults'
import { money, ruleName, score } from './commerceLabels'

export type Feedback = 'Pertinent' | 'Peu pertinent'

export default function CommerceOpportunity({ run, feedback, onFeedback, onRun }: {
  onRun: (run: CommerceRun) => void
  run: CommerceRun | null
  feedback: Record<string, Feedback>
  onFeedback: (key: string, value: Feedback) => void
}) {
  const { runId, position } = useParams()
  const index = Number(position) - 1
  const report = run?.report
  const signal = run?.id === runId && report && !report.rejet && /^[1-9]\d*$/.test(position ?? '')
    ? report.signaux[index] : undefined
  if (!run || !report || !signal || !position) return <section className="commerce">
    <h2>Fiche opportunité</h2><article className="card">
      <p>Cette opportunité est indisponible dans le rapport chargé.</p>
      <Link className="commerce-button" to="/opportunites">Consulter les opportunités</Link>
    </article>
  </section>
  const invoices = [...new Set(signal.lignes)]
  return <section className="commerce commerce-opportunity">
    <div className="commerce-controls commerce-no-print">
      <Link className="commerce-link" to="/opportunites">← Toutes les opportunités</Link>
      <button className="commerce-button secondary" onClick={async () => {
        try {
          if(run.mode==='fichier') await readRun(run.id)
          window.print()
        } catch {window.alert('Impression indisponible. Vérifiez vos droits.')}
      }} title="Imprimer ou enregistrer au format PDF">
        <Printer aria-hidden="true"/> Exporter en PDF
      </button>
    </div>
    <CommerceOrigin run={run}/>
    <h2>Fiche opportunité</h2>
    <article className="card">
      <span className="commerce-code">{signal.regle}</span>
      <h3>{ruleName(signal.regle)} · {signal.perimetre}</h3>
      <Metrics items={[
        ['Identifiant du signal', signal.id || 'Non renseigné'],
        ['Potentiel maximal', money(signal.potentiel)],
        ['Niveau de confiance', score(signal.confiance, ' / 100')],
        ['Lignes concernées', String(signal.nb_lignes)],
        ['Statut de l’opportunité', signal.statut || 'Non renseigné'],
      ]}/>
      <p>Les potentiels sont des bornes maximales, non cumulables.</p>
    </article>
    <div className="commerce-split">
      <article className="card">
        <h3>Description du signal</h3>
        <p>{signal.analyse === 'OK' ? ruleName(signal.regle) : signal.analyse}</p>
        <h3>Détail du calcul fourni par le moteur</h3>
        <p>{signal.detail || 'Non disponible'}</p>
        <h3>Hypothèses</h3>
        {signal.hypotheses?.length ? <ul>{signal.hypotheses.map((item, i) => <li key={i}>{item}</li>)}</ul> : <p>Non renseignées</p>}
      </article>
      <article className="card">
        <h3>Traçabilité des données</h3>
        <p>Fichier source · {report.fichier}</p>
        <p>Périmètre · {signal.perimetre}</p>
        <h3>Factures concernées</h3>
        {invoices.length ? <ul className="commerce-invoices">{invoices.map(invoice => <li key={invoice}>{invoice}</li>)}</ul> : <p>Non renseignées</p>}
      </article>
    </div>
    <div className="commerce-split">
      <article className="card">
        <h3>Impact / Effort</h3>
        <Metrics items={[['Impact', signal.impact || 'Non renseigné'], ['Effort', signal.effort || 'Non renseigné']]}/>
      </article>
      <article className="card">
        <h3>Historique</h3>
        {signal.historique?.length && <p>Dernière modification · {signal.historique.at(-1)}</p>}
        {signal.historique?.length ? <ul>{signal.historique.map((item, i) => <li key={i}>{item}</li>)}</ul> : <p>Aucune modification enregistrée</p>}
      </article>
    </div>
    {run.mode === 'fichier' && signal.id
      ? <Review key={signal.id} id={run.id} sid={signal.id} status={signal.statut} opinion={signal.avis} onRun={onRun}/>
      : <article className="card commerce-no-print">
      <h3>Avis sur le signal</h3>
      <p>Votre avis est conservé pendant cette session de navigation.</p>
      <div className="commerce-controls">
        {(['Pertinent', 'Peu pertinent'] as const).map(value => <button key={value} className="commerce-button secondary"
          aria-pressed={feedback[position] === value} onClick={() => onFeedback(position, value)}>{value}</button>)}
      </div>
      <p role="status">{feedback[position] ? 'Avis enregistré pour cette session · ' + feedback[position] : 'Aucun avis renseigné.'}</p>
    </article>}
  </section>
}

function Review({ id, sid, status, opinion, onRun }: {
  id: string; sid: string; status?: string; opinion?: string; onRun: (run: CommerceRun) => void
}) {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  return <form className="card commerce-no-print" onChange={() => setMessage('Modifications non enregistrées.')} onSubmit={async event => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setMessage('')
    try {
      const updated = await saveReview(id, sid, String(form.get('status')), String(form.get('opinion')))
      if (sessionStorage.getItem('commerce.id') === id) onRun(updated)
      void refresh()
      setMessage('Suivi enregistré.')
    } catch (e) {
      setMessage((e as Error).message)
    } finally {
      setBusy(false)
    }
  }}>
    <h3>Suivi de l’opportunité</h3>
    <p>Le suivi est partagé entre les versions de la même clé commerciale.</p>
    <div className="commerce-controls">
      <label>Statut<select name="status" required disabled={busy} defaultValue={status ?? ''}>
        <option value="" disabled>Choisir</option>
        {['À traiter', 'En cours', 'Traitée', 'Écartée'].map(x => <option key={x}>{x}</option>)}
      </select></label>
      <label>Avis<select name="opinion" defaultValue={opinion ?? ''} disabled={busy}>
        <option value="" disabled>Sans avis</option><option>Pertinent</option><option>Peu pertinent</option>
      </select></label>
      <button className="commerce-button" disabled={busy}>{busy?'Enregistrement…':'Enregistrer'}</button>
    </div>
    <p role="status">{message}</p>
  </form>
}
