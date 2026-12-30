const root = 'http://127.0.0.1:8000'
type User = {id:number;tenant_id:number;name:string;company:string;admin:boolean;full:boolean;upload:boolean;role:string}
export let user: User | undefined
export const demoMode = sessionStorage.getItem('probita.demo') === '1'

export async function http(url:string, init:RequestInit={}) {
  if (demoMode) throw Error('Mode démonstration')
  const headers = new Headers(init.headers)
  if (user) headers.set('X-Account',String(user.id))
  if (init.method === 'POST') headers.set('X-Probita','1')
  const response = await fetch(url,{...init, headers,credentials:'include'})
  if (response.status===401 && user) {
    sessionStorage.removeItem('commerce.id')
    location.replace('/connexion?expiration')
  }
  return response
}

export async function api<T>(path:string, data?:unknown):Promise<T> {
  const res = await http(root+path,data===undefined?{}:{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)
  }).catch(()=>{throw Error('Service local inaccessible.')})
  const body = await res.json()
  if (!res.ok) throw Error(body.detail || 'Opération refusée.')
  return body
}

export async function restore() {
  if (!demoMode) user = await api<User>('/auth/me').catch(()=>undefined)
  return !!user || demoMode
}

export function allowed(path:string) {
  if (path==='/utilisateurs') return !!user?.admin
  if (['/historique','/parametres'].includes(path)) return !!user?.full
  if (path==='/importation') return demoMode || !!user?.upload
  if (['/resultat','/opportunites','/rapports'].includes(path)) return demoMode || !!user?.full
  return true
}
