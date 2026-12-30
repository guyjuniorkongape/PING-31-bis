import { http } from './auth'
import type { CommerceReport, CommerceRun, CommerceSource } from '../types/commerce'

export const commerceAssets = import.meta.env.BASE_URL + 'commerce/'
export const commerceEndpoint = 'http://127.0.0.1:8000/commerce/analyses'
export const datasets = [
  { key: 'jeu_1_modele', label: 'Jeu 1 · Modèle' },
  { key: 'jeu_2_bon', label: 'Jeu 2 · Bonne qualité' },
  { key: 'jeu_3_moyen', label: 'Jeu 3 · Qualité moyenne' },
  { key: 'jeu_4_mediocre', label: 'Jeu 4 · Qualité médiocre' },
  { key: 'jeu_5_mauvais', label: 'Jeu 5 · Rejet du fichier' },
]

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

const isString = (value: unknown) => typeof value === 'string'
const isNumber = (value: unknown) => typeof value === 'number' && Number.isFinite(value)
const isStrings = (value: unknown) => Array.isArray(value) && value.every(isString)
const isScore = (value: unknown) => isNumber(value) && Number(value) >= 0 && Number(value) <= 100
const isCount = (value: unknown) => isNumber(value) && Number.isInteger(value) && Number(value) >= 0

function isSignal(value: unknown) {
  if (!isRecord(value)) return false
  return ['regle', 'perimetre', 'analyse', 'detail'].every(key => isString(value[key]))
    && isStrings(value.lignes) && isCount(value.nb_lignes) && isScore(value.confiance)
    && (value.potentiel === null || isNumber(value.potentiel))
    && ['id', 'impact', 'effort', 'statut'].every(key => value[key] === undefined || isString(value[key]))
    && ['hypotheses', 'historique'].every(key => value[key] === undefined || isStrings(value[key]))
}

function isReport(value: unknown): value is CommerceReport {
  if (!isRecord(value) || !isString(value.fichier) || !isStrings(value.motifs) || !Array.isArray(value.signaux)) return false
  if (value.rejet === true) return value.dq === null && value.signaux.length === 0
  return value.rejet === false && (value.dq === null || isScore(value.dq))
    && isCount(value.lignes) && isCount(value.lignes_valides) && Number(value.lignes_valides) <= Number(value.lignes)
    && isScore(value.confiance_globale) && value.signaux.every(isSignal)
    && Array.isArray(value.non_analysables) && value.non_analysables.every(isSignal)
    && Array.isArray(value.exclusions) && value.exclusions.every(entry =>
      isRecord(entry) && isCount(entry.ligne) && isString(entry.motif))
    && isRecord(value.par_regle) && Object.values(value.par_regle).every(entry =>
      isRecord(entry) && isCount(entry.nb) && isNumber(entry.potentiel_max))
    && (value.periode == null || (isRecord(value.periode)
      && [value.periode.debut, value.periode.fin].every(date =>
        isString(date) && /^\d{4}-\d{2}-\d{2}$/.test(String(date)) && Number.isFinite(Date.parse(String(date))))
      && String(value.periode.debut) <= String(value.periode.fin)))
}

export async function analyzeCommerce(source: CommerceSource, signal: AbortSignal, approve = false): Promise<CommerceRun> {
  let response: Response
  if (source.type === 'demonstration') {
    if (!datasets.some(dataset => dataset.key === source.key)) throw new Error('Jeu de test inconnu.')
    response = await fetch(commerceAssets + source.key + '.json', { signal })
  } else {
    const body = new FormData()
    body.append('file', source.file)
    if (approve) body.append('approve_changes', 'true')
    response = await request('', { method: 'POST', body, signal })
  }
  if (!response.ok) throw new Error('Le rapport est indisponible. Réessayez.')
  return decode(response, source.type)
}

async function decode(response: Response, mode: CommerceRun['mode']): Promise<CommerceRun> {
  const report: unknown = await response.json().catch(() => null)
  if (!isReport(report)) throw new Error('Le rapport reçu ne respecte pas le format attendu.')
  const id = Array.from(crypto.getRandomValues(new Uint32Array(2)), part => part.toString(36)).join('-')
  if (mode === 'fichier' && !report.rejet) {
    if (typeof report.analysis_id !== 'string' || !/^[1-9]\d*$/.test(report.analysis_id)) throw new Error('Identifiant d’analyse invalide.')
    return { id: report.analysis_id, mode, report }
  }
  return { id, mode, report }
}

export class VersionConflict extends Error {}

async function request(path: string, init?: RequestInit) {
  const response = await http(commerceEndpoint + path, init).catch(() => {
    throw new Error('Service Commerce inaccessible. Vérifiez que le serveur Python est démarré. Stockage local non confirmé.')
  })
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    if (init?.method === 'POST' && response.status >= 500) {
      throw new Error("Stockage local : échec de l’enregistrement. La sauvegarde n’est pas confirmée. " +
        (typeof error?.detail === 'string' ? error.detail : 'Vérifiez l’historique avant de réessayer.'))
    }
    if (response.status === 409) throw new VersionConflict(error?.detail)
    throw new Error(typeof error?.detail === 'string' ? error.detail : 'Requête Commerce refusée.')
  }
  return response
}

export interface HistoryRow {
  batch_id: string
  analysis_id: string | null
  fichier: string
  created_at: string
  dq: number | null
  status: string
}

export async function historyRows(params=''): Promise<HistoryRow[]> {
  const rows = await (await request('?'+params)).json()
  if (!Array.isArray(rows)) throw new Error('Historique invalide.')
  return rows
}

export async function readRun(id: string) {
  return decode(await request('/' + encodeURIComponent(id)), 'fichier')
}

export async function saveReview(id: string, sid: string, statut: string, avis: string) {
  return decode(await request(`/${id}/opportunites/${sid}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ statut, avis: avis || null }),
  }), 'fichier')
}
