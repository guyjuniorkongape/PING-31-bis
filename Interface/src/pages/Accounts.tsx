import { useState,useEffect,type FormEvent } from 'react'
import { api,user } from '../services/auth'
import { Link } from 'react-router-dom'

const fields={name:'Raison sociale',sector:'Secteur d’activité',employee_count:'Effectif',annual_revenue:'Chiffre d’affaires annuel (€)'}
type Company = Record<string,string|null>
type Account={name:string;email:string;role:string;can_import:boolean;is_active:boolean;id:number}

export function Profile({home}:{home:boolean}) {
  const [data,set]=useState<Company>()
  const [editing,edit]=useState(false)
  const [message,say]=useState(sessionStorage.getItem('saved')||'')
  useEffect(()=>{
    sessionStorage.removeItem('saved')
    api<Company>('/profile').then(set).catch(e=>say(e.message))
  },[])
  async function save(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form=new FormData(event.currentTarget)
    try {
      if(editing){
        await api('/profile',Object.fromEntries([...form].map(([key,v])=>[key,v||null])))
        sessionStorage.setItem('saved','Profil enregistré.')
        location.reload()
      } else {
        await api('/auth/change-password',Object.fromEntries(form))
        sessionStorage.removeItem('commerce.id')
        location.replace('/connexion')
      }
    } catch(e){say((e as Error).message)}
  }
  return <section className="commerce">
    <h2>{home?'Vue d’ensemble':'Profil de l’entreprise'}</h2>
    <p role="status">{message}</p>
    {data && !editing && <dl className="card">{Object.entries(fields).map(([k,label])=>
      <div key={k}><dt>{label}</dt><dd>{data[k]??'Non renseigné'}</dd></div>)}</dl>}
    {home ? <div className="commerce-controls"><Link className="commerce-button" to="/profil">Mon profil</Link>
      {user?.upload && <Link className="commerce-button" to="/importation">Importer un classeur</Link>}
      {user?.full && <Link className="commerce-button" to="/historique">Historique des analyses</Link>}</div>
    : editing && data ? <form className="commerce-controls card" onSubmit={save}>
      {Object.entries(fields).map(([k,label])=><label key={k}>{label}<input name={k} required={k==='name'} defaultValue={data[k]??''}
        type={['name','sector'].includes(k)?'text':'number'} min="0" step={k==='annual_revenue'?'.01':'1'}/></label>)}
      <button className="commerce-button">Enregistrer</button><button type="button" className="commerce-button secondary" onClick={()=>edit(false)}>Annuler</button>
    </form> : <>
      {user?.admin && data && <button className="commerce-button" onClick={()=>edit(true)}>Modifier le profil</button>}
      <h3>Sécurité du compte</h3>
      <form className="card commerce-controls" onSubmit={save}>
        <label>Mot de passe actuel<input name="current" type="password" autoComplete="current-password" required/></label>
        <label>Nouveau mot de passe (12 à 128 caractères)<input name="password" type="password" autoComplete="new-password" minLength={12} maxLength={128} required/></label>
        <button className="commerce-button">Modifier et me déconnecter</button>
      </form></>}
  </section>
}

export function Users(){
  const [rows,set]=useState<Account[]>([])
  const [item,select]=useState<Account>()
  const [q,search]=useState('')
  const [message,say]=useState('')
  const [busy,wait]=useState(false)
  useEffect(()=>{api<Account[]>('/users').then(set).catch(e=>say(e.message))},[])
  async function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault()
    const form=e.currentTarget
    const f=new FormData(form)
    wait(true)
    try {
      await api('/users',{...Object.fromEntries(f),id:item?.id,is_active:f.has('is_active'),can_import:f.has('can_import')})
      form.reset()
      select(undefined)
      say('Compte enregistré.')
      set(await api<Account[]>('/users'))
    } catch(e){say((e as Error).message)} finally{wait(false)}
  }
  return <section className="commerce"><h2>Gestion des utilisateurs</h2>
    <article className="card"><h3>{item?'Modifier le compte':'Créer un compte'}</h3>
      <form key={item?.id??0} className="commerce-controls" onSubmit={submit}>
        <label>Nom<input required name="name" defaultValue={item?.name}/></label>
        <label>Adresse e-mail<input required type="email" name="email" defaultValue={item?.email}/></label>
        <label>Rôle<select name="role" defaultValue={item?.role}>
          <option value="STANDARD">Standard</option><option value="HABILITE_MARGES">Habilité marges</option><option value="ADMIN_CLIENT">Administrateur client</option>
        </select></label>
        <label>Actif<input type="checkbox" name="is_active" defaultChecked={item?.is_active??true}/></label>
        <label>Import (habilité marges)<input type="checkbox" name="can_import" defaultChecked={item?.can_import}/></label>
        <label>{item?'Réinitialiser (facultatif)':'Mot de passe'} · 12 à 128 caractères<input required={!item} name="password" type="password" autoComplete="new-password" minLength={12} maxLength={128}/></label>
        <button className="commerce-button" disabled={busy}>Enregistrer</button>
        {item && <button type="button" className="commerce-button secondary" onClick={()=>select(undefined)}>Annuler</button>}
      </form><p role="status">{message}</p></article>
    <div className="commerce-controls"><label>Rechercher un utilisateur<input type="search" value={q} onChange={e=>search(e.target.value)}/></label></div>
    <div className="table card"><table><thead><tr>{['Nom','E-mail','Rôle','État','Action'].map(k=><th key={k}>{k}</th>)}</tr></thead>
      <tbody>{rows.filter(r=>(r.name+' '+r.email).toLowerCase().includes(q.toLowerCase())).map(r=><tr key={r.id}>
        <td>{r.name}</td><td>{r.email}</td><td>{r.role}</td><td>{r.is_active?'Actif':'Désactivé'}</td>
        <td>{user?.id===r.id?'Vous':<button className="commerce-button secondary" onClick={()=>{select(r);say('');document.querySelector('main')?.scrollTo(0,0)}}>Modifier</button>}</td>
      </tr>)}</tbody></table></div>
  </section>
}
