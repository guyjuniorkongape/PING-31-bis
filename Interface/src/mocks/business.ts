import type { Dashboard } from '../types/business'

export const example: Dashboard = {
  company: { name: 'Atelier Horizon', size: 'PME', sector: 'Mobilier professionnel', revenue: '3 480 000 €', employees: 36 },
  focus: 'Fidélisation et réactivation des clients',
  recommendations: [
    { title: 'Relancer les clients inactifs', reason: 'Plusieurs clients réguliers ont espacé leurs commandes.', priority: 'Haute', signal: 'Baisse de fréquence' },
    { title: 'Renforcer le suivi après livraison', reason: 'Peu de nouveaux clients passent une deuxième commande.', priority: 'Moyenne', signal: 'Faible taux de réachat' },
  ],
  actions: [
    { rank: 1, title: 'Contacter les comptes inactifs', priority: 'Haute', impact: 'Élevé', effort: 'Faible' },
    { rank: 2, title: 'Organiser un suivi à 30 jours', priority: 'Moyenne', impact: 'Modéré', effort: 'Moyenne' },
  ],
}
