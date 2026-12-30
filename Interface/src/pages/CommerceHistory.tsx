import { Storage } from './Sync'
import { refresh } from '../services/sync'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { historyRows, readRun, type HistoryRow } from '../services/commerce'
import type { CommerceRun } from '../types/commerce'

export default function CommerceHistory({ onRun }: { onRun: (run: CommerceRun) => void }) {
  const [rows, setRows] = useState<HistoryRow[]>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [reload,retry]=useState(0)
  const [params,filter]=useState('')
  const [page,go]=useState(1)
  const navigate = useNavigate()
  useEffect(() => {
    void refresh()
    let live=true
    historyRows(params+'&page='+page).then(data=>{if(live)setRows(data)}).catch(e=>{if(live)setError(e.message)})
    return ()=>{live=false}
  }, [params,page,reload])
  function change(n:number,next=params){
    if(n===page && next===params)retry(v=>v+1)
    setRows(undefined)
    setError('')
    filter(next)
    go(n)
  }

  async function open(id: string) {
    setBusy(true)
    setError('')
    try {
      onRun(await readRun(id))
      navigate('/resultat')
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  return <section className="commerce">
    <small>Analyse réelle · Base locale</small>
    <h2>Historique des analyses</h2>
    <form className="card commerce-controls" onSubmit={e=>{
      e.preventDefault()
      const args=new URLSearchParams()
      new FormData(e.currentTarget).forEach((v,k)=>{if(v)args.set(k,String(v))})
      change(1,args.toString())
    }} onReset={()=>change(1,'')}>
      <label>Fichier ou n° de rapport<input type="search" name="q"/></label>
      <label>Du<input type="date" name="start"/></label><label>Au<input type="date" name="end"/></label>
      <label>Qualité minimale (%)<input type="number" step=".1" min="0" max="100" name="dq"/></label>
      <label>Synchronisation<select name="state">{Object.entries({'':'Tous',local:'Local',pending:'En attente',synced:'À jour',failed:'Échec',conflict:'Conflit'}).map(([v,k])=><option key={v} value={v}>{k}</option>)}</select></label>
      <label>Date<select name="asc"><option value="">Plus récentes</option><option value="true">Plus anciennes</option></select></label>
      <button className="commerce-button">Filtrer</button><button type="reset" className="commerce-button secondary">Effacer</button>
    </form>
    <div className="commerce-controls"><button className="commerce-button" disabled={page===1} onClick={()=>change(page-1)}>Précédent</button>
    Page {page}<button className="commerce-button" disabled={!rows||rows.length<=10} onClick={()=>change(page+1)}>Suivant</button></div>
    {error && <p className="commerce-error" role="alert">{error}</p>}
    {!rows && !error && <p role="status">Chargement…</p>}
    {rows && (rows.length === 0 ? <p>Aucune analyse correspondante.</p> :
      <article className="card table records"><table>
        <caption>10 imports par page</caption>
        <thead><tr><th>Date</th><th>Fichier</th><th>Qualité</th><th>Stockage</th><th>Rapport</th></tr></thead>
        <tbody>{rows.slice(0,10).map(row => <tr key={row.batch_id}>
          <td>{new Date(row.created_at).toLocaleString('fr-FR')}</td><td><span className="filename" title={row.fichier} tabIndex={0}>{row.fichier}</span></td>
          <td>{row.dq === null ? '—' : row.dq + ' %'}</td>
          <td>{row.analysis_id && <Storage compact id={row.analysis_id}/>}</td>
          <td>{row.analysis_id ? <button className="commerce-button" disabled={busy}
            onClick={() => void open(row.analysis_id!)}>Ouvrir #{row.analysis_id}</button> : row.status==='REJECTED'?'Refusé':'Indisponible'}</td>
        </tr>)}</tbody>
      </table></article>)}
  </section>
}
