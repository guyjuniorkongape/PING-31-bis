export interface CommerceSignal {
  id?: string
  regle: string
  perimetre: string
  lignes: string[]
  nb_lignes: number
  potentiel: number | null
  confiance: number
  analyse: string
  detail: string
  hypotheses?: string[]
  impact?: string
  effort?: string
  avis?: string
  statut?: string
  historique?: string[]
}

interface BaseReport {
  unchanged?: boolean
  analysis_id?: string
  fichier: string
  motifs: string[]
}

export type CommerceReport =
  | (BaseReport & { rejet: true; dq: null; signaux: [] })
  | (BaseReport & {
      rejet: false
      dq: number | null
      lignes: number
      lignes_valides: number
      exclusions: { ligne: number; motif: string }[]
      signaux: CommerceSignal[]
      non_analysables: CommerceSignal[]
      par_regle: Record<string, { nb: number; potentiel_max: number }>
      confiance_globale: number
      periode?: { debut: string; fin: string } | null
    })

export type CommerceSource = { type: 'fichier'; file: File } | { type: 'demonstration'; key: string }
export interface CommerceRun {
  id: string
  mode: CommerceSource['type']
  report: CommerceReport
}
