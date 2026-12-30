import {user} from '../services/auth'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { attempts, refresh, runSync, useSync, type Attempt } from '../services/sync'
import './Sync.css'

const labels = {
  unknown: 'Non vérifié', local: 'Local uniquement', off: 'Désactivée', pending: 'En attente',
  synced: 'À jour', failed: 'Échec', conflict: 'Conflit', busy: 'En cours',
  up: 'Disponible', down: 'Indisponible', empty: 'Aucun envoi',
}
const date = (time?: string | null) => time ? new Date(time).toLocaleString('fr-FR') : '—'

function Badge({ label, state, text }: { label: string; state: keyof typeof labels; text?: string }) {
  return <span className={'db-badge db-' + state}>{label} : <b>{text ?? labels[state]}</b></span>
}

const connection = (ok?: boolean | null) => ok === null ? 'off' : ok === undefined ? 'unknown' : ok ? 'up' : 'down'

function Indicators() {
  const { local, cloud, summary: s, busy } = useSync()
  const state = busy || s?.running ? 'busy' : !s ? 'unknown' : s.conflicts ? 'conflict' :
    s.failed ? 'failed' : s.pending ? 'pending' : s.mode === 'off' ? 'off' : s.synced ? 'synced' : 'empty'
  return <span className="db-line">
    <Badge label="Base locale" state={connection(local)}/>
    <Badge label="Base cloud (test)" state={connection(cloud)}/>
    <Badge label="Synchronisation" state={state}/>
  </span>
}

export function SyncHeader() {
  return <Link to="/parametres" className="db-link"><Indicators/></Link>
}

export function Storage({ id, compact = false }: { id: string; compact?: boolean }) {
  const { summary, cloud } = useSync()
  const report = summary?.reports[id]
  useEffect(() => { if (!compact) void refresh() }, [id, compact])
  if (!report) return <span className="db-line">Stockage non vérifié</span>
  if(compact) return <div className="db-compact">
    <Badge label="Local" state="up" text="Enregistré"/>
    <Badge label="Cloud test" state={report.cloud_saved?'up':report.state} text={report.cloud_saved?'Enregistré':'Non confirmé'}/>
    <Badge label="Synchro" state={report.state}/>
  </div>
  return <div className="db-storage">
    <span className="db-line">
      <Badge label="Stockage local" state={report.local_saved ? 'up' : 'failed'} text={report.local_saved ? 'Enregistré' : 'Échec'}/>
      <Badge label="Stockage cloud (test)" state={report.cloud_saved ? 'up' : report.state}
        text={report.cloud_saved ? 'Enregistré' : report.state === 'failed' ? 'Non confirmé' : 'Non enregistré'}/>
      <Badge label="Synchronisation" state={report.state}/>
    </span>
    <span>Dernière synchronisation : {date(report.last_success)}</span>
    {!compact && report.state === 'conflict' && <p>Versions en conflit. Les deux versions sont conservées. Contactez le responsable de la base.</p>}
    {!compact && (report.state === 'failed' || report.state === 'pending') && cloud === false &&
      <p>Les données sont enregistrées localement. Elles seront synchronisées avec le cloud lorsque la connexion sera rétablie.</p>}
    {!compact && report.state === 'local' && <p>Cette analyse ne fait pas partie des jeux autorisés pour la synchronisation.</p>}
    {!compact && report.cloud_saved && report.state !== 'synced' && <p>Le suivi de cette opportunité reste à synchroniser.</p>}
  </div>
}

export function SyncSettings() {
  const { summary: s, busy } = useSync()
  const [rows, setRows] = useState<Attempt[]>([])
  const [message, setMessage] = useState('')
  const [details, setDetails] = useState(false)
  const [error, setError] = useState(false)
  useEffect(() => {
    let active = true
    attempts().then(data => {
      if (active) {
        setRows(data)
        setError(false)
      }
    }).catch(() => { if (active) setError(true) })
    return () => { active = false }
  }, [s])
  async function run(retry: boolean) {
    setMessage('Synchronisation en cours…')
    try {
      const result = await runSync(retry)
      setMessage('Éléments confirmés pendant cette exécution : ' + result.processed)
    } catch { setMessage('Synchronisation non confirmée. Actualisez l’état.') }
  }
  const disabled = !user?.admin || busy || s?.running || s?.mode !== 'mock' || !!s.conflicts
  return <section className="commerce">
    <small>Paramètres · Mode de stockage : Hybride</small>
    <h2>Base de données et synchronisation</h2>
    <article className="card">
      <Indicators/>
      <p>Cloud de test sur cet ordinateur · Aucun transfert vers Neon.</p>
      <dl className="commerce-metrics">
        <div><dt>Dernière synchronisation réussie</dt><dd>{date(s?.last_success)}</dd></div>
        <div><dt>En attente</dt><dd>{s?.pending ?? '—'}</dd></div>
        <div><dt>Échecs</dt><dd>{s?.failed ?? '—'}</dd></div>
        <div><dt>Conflits</dt><dd>{s?.conflicts ?? '—'}</dd></div>
      </dl>
      {s?.last_error && <p>Dernier incident historique : {s.last_error}</p>}
      {!!s?.conflicts && <p role="alert">File suspendue. Les deux versions sont conservées. Demandez une vérification avant toute reprise.</p>}
      <div className="commerce-controls">
        {user?.admin && <button className="commerce-button" disabled={disabled} onClick={() => void run(false)}>Synchroniser maintenant</button>}
        <button className="commerce-button secondary" onClick={() => void refresh()}>Actualiser l’état</button>
        {user?.admin && <button className="commerce-button secondary" disabled={disabled || !s?.failed} onClick={() => void run(true)}>Réessayer les synchronisations échouées</button>}
      </div>
      <p role="status">{message}</p>
    </article>
    <article className="card">
      <h3>Historique de synchronisation</h3>
      <button className="commerce-button secondary" aria-expanded={details} onClick={() => setDetails(!details)}>
        {details ? 'Masquer les détails' : 'Consulter les détails'}
      </button>
      {error ? <p role="alert">Historique indisponible.</p> : !rows.length ? <p>Aucune tentative.</p> :
        <div className="table"><table><thead><tr><th>Date</th><th>Rapport</th><th>Résultat</th>{details && <th>Motif</th>}</tr></thead>
          <tbody>{rows.slice(0, details ? 100 : 5).map(row => <tr key={row.id}>
            <td>{date(row.attempted_at)}</td><td>#{row.analysis_id}</td>
            <td><Badge label={row.feedback ? 'Suivi' : 'Analyse'} state={row.state}/>{row.state!== 'synced' && (row.current_state==='synced'?' · Résolu':row.current_state==='conflict'?' · Conflit actuel':' · Non résolu')}</td>
            {details && <td>{row.reason || '—'}</td>}
          </tr>)}</tbody>
        </table></div>}
    </article>
  </section>
}
