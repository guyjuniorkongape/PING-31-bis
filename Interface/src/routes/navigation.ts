import { House, Building2, FileUp, ChartColumn, Target, Gauge, Compass, ListOrdered, Files, History, Settings } from 'lucide-react'

export const groups = [
  { title: 'Général', items: [
    { path: '/', label: 'Accueil', icon: House, hint: 'Vue d’ensemble' },
    { path: '/profil', label: 'Profil entreprise', icon: Building2, hint: 'Consulter les informations de l’entreprise.' },
    { path: '/importation', label: 'Importation des données', icon: FileUp, hint: 'Charger et vérifier les fichiers commerciaux.' },
  ] },
  { title: 'Commerce', items: [
    { path: '/resultat', label: 'Aperçu des résultats', icon: ChartColumn, hint: 'Examiner les résultats de l’analyse commerciale.' },
    { path: '/opportunites', label: 'Opportunités', icon: Target, hint: 'Explorer les signaux et les potentiels associés.' },
  ] },
  { title: 'Stratégie commerciale', items: [
    { path: '/isc', label: 'Indicateurs ISC', icon: Gauge, hint: 'Suivre les indicateurs de stratégie commerciale.' },
    { path: '/recommandations', label: 'Recommandations stratégiques', icon: Compass, hint: 'Comprendre les orientations proposées et leurs motifs.' },
    { path: '/plan', label: "Plan d'action priorisé", icon: ListOrdered, hint: 'Comparer les actions selon leur impact et leur difficulté.' },
    { path: '/rapports', label: 'Rapports', icon: Files, hint: 'Consulter et exporter les rapports d’analyse.' },
  ] },
  { title: 'Administration', items: [
    { path: '/historique', label: 'Historique', icon: History, hint: 'Retrouver les analyses précédentes.' },
    { path: '/utilisateurs',label:'Gestion des utilisateurs',icon:Building2,hint:'Comptes locaux' },
    { path: '/parametres', label: 'Paramètres', icon: Settings, hint: 'Configurer les préférences de votre espace.' },
  ] },
]
export const pages = groups.flatMap(group => group.items)
