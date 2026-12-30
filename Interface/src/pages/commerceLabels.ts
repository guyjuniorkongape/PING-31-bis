const ruleNames: Record<string, string> = {
  SR001: 'Dispersion des prix', SR002: 'Écart entre segments', SR003: 'Dérive de remise client',
  SR004: 'Baisse du prix net', SR005: 'Baisse de volume', SR006: 'Remise hors seuil',
  SR007: 'Remise sans grille', SR008: 'Dérive des remises', SR009: 'Dérogations récurrentes',
  SR010: 'Vente sous le coût', SR011: 'Hausse de coût non répercutée', SR012: 'Érosion de marge',
  SR013: 'Marge client négative', SR014: 'Concentration du chiffre d’affaires',
  SR015: 'Décroissance du chiffre d’affaires', SR016: 'Écart à la grille',
}

export const ruleName = (code: string) => Object.hasOwn(ruleNames, code) ? ruleNames[code] : code
export const number = new Intl.NumberFormat('fr-FR')
const currency = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' })
export const date = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium', timeZone: 'UTC' })
export const money = (value: number | null) => value === null ? 'Non disponible' : currency.format(value)
export const score = (value: number | null, unit: string) => value === null ? 'Non disponible' : number.format(value) + unit
