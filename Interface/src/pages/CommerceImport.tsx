import {user} from '../services/auth'
import {useSync} from '../services/sync'
import { useEffect, useRef, useState } from 'react'
import { Download, FileSpreadsheet, Upload } from 'lucide-react'
import { Link } from 'react-router-dom'
import { analyzeCommerce, commerceAssets, VersionConflict, datasets } from '../services/commerce'
import type { CommerceRun, CommerceSource } from '../types/commerce'
import { CommerceOrigin, QualitySummary } from './CommerceResults'

const fileSize = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 })

export default function CommerceImport({ run, onRun }: { run: CommerceRun | null; onRun: (run: CommerceRun) => void }) {
  const {cloud,local}=useSync()
  const [file, setFile] = useState<File | null>(null)
  const [dataset, setDataset] = useState('')
  const [drop, setDrop] = useState(false)
  const [fileError, setFileError] = useState('')
  const [analysisError, setAnalysisError] = useState('')
  const [conflict, setConflict] = useState(false)
  const [busy, setBusy] = useState<CommerceSource['type'] | null>(null)
  const [showReport, setShowReport] = useState(true)
  const dialog=useRef<HTMLDialogElement>(null)
  useEffect(()=>{if(conflict) dialog.current?.showModal()},[conflict])
  const input = useRef<HTMLInputElement>(null)
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])

  function choose(candidate: File | null) {
    setShowReport(false)
    setConflict(false)
    setAnalysisError('')
    if (!candidate) {
      setFile(null)
      setFileError('')
    } else if (candidate.size>15*1024**2) {
      setFile(null)
      setFileError('Classeur trop volumineux (15 Mo maximum).')
    } else if (!/\.xlsx$/i.test(candidate.name) || !candidate.size) {
      setFile(null)
      setFileError(!/\.xlsx$/i.test(candidate.name)
        ? 'Format refusé. Sélectionnez un classeur .xlsx.'
        : 'Fichier refusé. Le classeur est vide.')
    } else {
      setFile(candidate)
      setFileError('')
    }
    if (input.current) input.current.value = ''
  }

  async function submit(source: CommerceSource, approve = false) {
    if (pending.current) return
    const request = new AbortController()
    pending.current = request
    setBusy(source.type)
    setConflict(false)
    setAnalysisError('')
    setShowReport(false)
    try {
      const result = await analyzeCommerce(source, request.signal, approve)
      if (!request.signal.aborted) {
        onRun(result)
        setShowReport(true)
      }
    } catch (error) {
      if (!request.signal.aborted) {
        setConflict(error instanceof VersionConflict)
        setAnalysisError(error instanceof Error && error.name !== 'TypeError'
          ? error.message : 'Impossible de joindre le service. Réessayez.')
      }
    } finally {
      pending.current = null
      if (!request.signal.aborted) setBusy(null)
    }
  }

  return <section className="commerce">
    <small>Module Commerce</small>
    <h2>Importation des données</h2>
    {user?.upload && <div className="commerce-split">
      <article className="card">
        <h3>Analyse réelle · Classeur de ventes</h3>
        {local===false && <p role="alert">Stockage local non confirmé. Vérifiez le service et la base locale.</p>}
        {cloud===false && local && <p role="status">Cloud de test indisponible. Vous pouvez continuer en local.</p>}
        <p>Utilisez uniquement les cinq classeurs de recette synthétiques · 15 Mo maximum</p>
        <div className={drop ? 'commerce-drop dragging' : 'commerce-drop'}
          onDragOver={event => { event.preventDefault(); if (!busy) setDrop(true) }}
          onDragLeave={() => setDrop(false)}
          onDrop={event => {
            event.preventDefault()
            setDrop(false)
            if (busy) return
            if (event.dataTransfer.files.length === 1) choose(event.dataTransfer.files[0])
            else {
              choose(null)
              setFileError('Déposez un seul classeur à la fois.')
            }
          }}>
          <Upload aria-hidden="true"/>
          <p>Déposez un classeur Excel ici</p>
          <input ref={input} type="file" accept=".xlsx" hidden disabled={!!busy}
            onChange={event => { if (event.target.files?.length) choose(event.target.files[0]) }}/>
          <button type="button" className="commerce-button secondary" disabled={!!busy} onClick={() => input.current?.click()}>
            {file ? 'Choisir un autre fichier' : 'Choisir un fichier'}
          </button>
        </div>
        {fileError && <p className="commerce-error" role="alert">{fileError}</p>}
        {file && <div className="commerce-file">
          <FileSpreadsheet aria-hidden="true"/>
          <div><strong>{file.name}</strong><p>Excel (.xlsx) · {fileSize.format(file.size / 1024)} Ko</p></div>
          <button className="commerce-button secondary" disabled={!!busy} onClick={() => choose(null)}>Retirer</button>
        </div>}
        <p role="status">{file ? 'Importation · Fichier sélectionné' : 'Importation · Aucun fichier sélectionné'}</p>
        <button className="commerce-button" disabled={!file || !!busy}
          onClick={() => { if (file) void submit({ type: 'fichier', file }) }}>Importer et analyser</button>
      </article>
      <article className="card">
        <h3>Format attendu</h3>
        <p>Classeur .xlsx. Placez les quatre sections sur le premier onglet, avec leurs titres en colonne B.</p>
        <ol>
          <li>Référentiel produits</li><li>Référentiel clients</li><li>Grille tarifaire</li><li>Lignes de factures de vente</li>
        </ol>
        <p>Colonnes obligatoires dans les ventes <code>customer_id</code> et <code>unit_price_net</code>. Utilisez des dates Excel ou le format JJ/MM/AAAA et des montants en EUR.</p>
        <p>Import CSV en attente d’intégration.</p>
        <a className="commerce-button secondary" href={commerceAssets + 'modele-commerce.xlsx'} download>
          <Download aria-hidden="true"/> Télécharger le modèle Excel
        </a>
      </article>
    </div>}
    <article className="card">
      <h3>Mode démonstration</h3>
      <p>Rapports précalculés par le moteur sur les jeux de recette synthétiques. Le classeur sélectionné reste distinct de cette démonstration.</p>
      <div className="commerce-controls">
        <label>Jeu de test<select value={dataset} disabled={!!busy} onChange={event => {
          setDataset(event.target.value)
          setConflict(false)
          setAnalysisError('')
          setShowReport(false)
        }}>
          <option value="">Choisir un jeu de test</option>
          {datasets.map(item => <option key={item.key} value={item.key}>{item.label}</option>)}
        </select></label>
        <button className="commerce-button" disabled={!dataset || !!busy}
          onClick={() => void submit({ type: 'demonstration', key: dataset })}>Charger le rapport de démonstration</button>
      </div>
    </article>
    {conflict && file && <dialog ref={dialog} onCancel={()=>setConflict(false)} className="card" aria-label="Nouvelle version">
      <p>Les anciennes versions resteront consultables. Créer une nouvelle version pour les clés modifiées de ce classeur ?</p>
      <button className="commerce-button" onClick={() => void submit({ type: 'fichier', file }, true)}>Confirmer la nouvelle version</button>
      <button className="commerce-button secondary" onClick={()=>setConflict(false)}>Annuler</button>
    </dialog>}
    {busy && <p role="status"><progress aria-label="Traitement en cours"/> {busy === 'fichier' ? 'Importation et analyse en cours…' : 'Chargement du rapport de démonstration…'}</p>}
    {analysisError && <p className="commerce-error" role="alert">{analysisError}</p>}
    {showReport && run && <article className="card">
      <CommerceOrigin run={run}/>
      <h3>{run.report.fichier}</h3>
      <p role="status">{run.report.rejet ? 'Importation refusée · Analyse indisponible' : run.mode === 'fichier' ? 'Analyse terminée · Rapport enregistré' : 'Rapport disponible'}</p>
      {run.report.unchanged && <p role="status">Classeur identique au dernier import. Rapport existant réutilisé.</p>}
      <QualitySummary report={run.report}/>
      {!run.report.rejet && <Link className="commerce-button" to="/resultat">Consulter les résultats</Link>}
    </article>}
  </section>
}
