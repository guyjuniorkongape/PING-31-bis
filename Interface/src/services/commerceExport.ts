import type { CommerceRun } from '../types/commerce'

function csvCell(value: string | number | null) {
  if (value === null) return ''
  if (typeof value === 'number') return String(value)
  // Neutralise les formules lorsqu’un CSV est ouvert dans un tableur.
  const safe = /^[\t\r\n]|^\s*[=+@-]/.test(value) ? "'" + value : value
  return '"' + safe.replaceAll('"', '""') + '"'
}

export function exportCommerceCsv(run: CommerceRun, kind: 'signaux' | 'rapport_qualite') {
  const { report } = run
  const rows = kind === 'signaux'
    ? [['regle', 'perimetre', 'nb_lignes', 'potentiel_borne_max_EUR', 'confiance', 'detail'],
      ...report.signaux.map(s => [s.regle, s.perimetre, s.nb_lignes, s.potentiel, s.confiance, s.detail])]
    : [['ligne', 'motif'], ...(report.rejet ? [] : report.exclusions.map(e => [e.ligne, e.motif]))]
  const url = URL.createObjectURL(new Blob(['\uFEFF', rows.map(row => row.map(csvCell).join(';')).join('\r\n'), '\r\n'],
    { type: 'text/csv;charset=utf-8' }))
  const anchor = document.createElement('a')
  const prefix = run.mode === 'demonstration' ? 'demonstration_' : ''
  const base = report.fichier.replace(/\.[^.]+$/, '').replace(/[<>:"/\\|?*]/g, '_')
  anchor.href = url
  anchor.download = prefix + base + '_' + kind + '.csv'
  anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
