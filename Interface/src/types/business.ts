export interface Dashboard {
  company: { name: string; size: string; sector: string; revenue: string; employees: number }
  focus: string
  recommendations: { title: string; reason: string; priority: string; signal: string }[]
  actions: { rank: number; title: string; priority: string; impact: string; effort: string }[]
}
