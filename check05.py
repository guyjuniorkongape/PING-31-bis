"""Synthetic tests on a restored copy only."""
import os
os.environ.update(POSTGRES_PORT='55435',SYNC_MODE='off',DB_MODE='local')
import secrets
import psycopg
from fastapi.testclient import TestClient
from api import app, auth, required


headers={'origin':'http://127.0.0.1:5173','X-Probita':'1'}
base='/commerce/analyses'


def create(tenant=None):
    login=dict(email=secrets.token_hex(8)+'@example.test',password=secrets.token_urlsafe(24))
    with psycopg.connect(host='127.0.0.1',port=55435,user='probita_admin',dbname='probita',
                         password=required('POSTGRES_PASSWORD')) as c:
        if not tenant:
            tenant=c.execute("INSERT INTO tenants(name) VALUES('Recette') RETURNING id").fetchone()[0]
        c.execute("""INSERT INTO users(tenant_id,email,name,password_hash,role)
          VALUES(%s,%s,'Recette',%s,'ADMIN_CLIENT')""",(tenant,login['email'],auth.encode(login['password'])))
    return dict(**login,tenant=tenant)


def test():
    a,b=TestClient(app,base_url="http://127.0.0.1:8000",headers=headers),TestClient(app,base_url="http://127.0.0.1:8000",headers=headers)
    first,second=create(1),create()
    def login(client,account):
        return client.post('/auth/login',json=account).status_code
    assert a.get(base).status_code==401
    assert TestClient(app,base_url="http://127.0.0.1:8000").post('/auth/login',json=first).status_code==403
    assert login(a,dict(first,password='incorrect'))==login(a,dict(first,email='missing'))==401
    assert login(a,first)==login(b,second)==200
    assert a.get('/auth/me').json()['admin']
    assert a.get('/audit').is_success
    assert b.post('/profile',json=dict(name='Entreprise',sector=None,employee_count=4,annual_revenue='22')).is_success
    assert b.get('/profile').json()['employee_count']==4
    aid=next(row['analysis_id'] for row in a.get(base).json() if row['analysis_id'])
    path=base+'/'+aid
    sid=a.get(path).json()['signaux'][0]['id']
    item=path+'/opportunites/'+sid
    assert b.get(base).json()==[] and not b.get('/sync/status').json()['reports']
    assert b.get(path).status_code==b.get(item).status_code==b.post(item,json={'statut':'En cours'}).status_code==404
    assert b.post('/sync/run').status_code==403
    assert a.post(item,json=dict(statut='En cours',user_id=2)).status_code==422
    assert a.post(item,json=dict(statut='En cours',avis='Pertinent')).is_success
    assert 'Recette' in a.get(item).json()['historique'][-1]
    account=dict(name='Test',email=secrets.token_hex(6)+'@example.test',role='STANDARD',password=first['password'])
    uid=b.post('/users',json=account).json()['id']
    credentials=dict(second,email=account['email'],password=account['password'])
    assert login(a,credentials)==200
    for url in (base,path,'/users','/sync/status','/audit'):
        assert a.get(url).status_code==403
    assert a.post('/users',json=dict(account,role='ADMIN_CLIENT')).status_code==403
    assert b.post('/users',json=dict(account,id=uid,is_active=False)).is_success
    assert a.get('/auth/me').status_code==401 and login(a,credentials)==401
    assert b.post('/auth/change-password',json=dict(current=second['password'],password=first['password'])).is_success
    assert b.get('/auth/me').status_code==401
    assert login(a,first)==200
    saved=a.cookies.get(auth.cookie)
    assert a.post('/auth/logout').is_success
    assert a.get(base,headers={'cookie':auth.cookie+'='+saved}).status_code==401
    assert login(a,first)==200
    with psycopg.connect(host='127.0.0.1',port=55435,user='probita_admin',dbname='probita',
                         password=required('POSTGRES_PASSWORD')) as c:
        c.execute("UPDATE local_sessions SET expires=now()-interval '1 minute' WHERE digest=%s",(auth.digest(a.cookies.get(auth.cookie)),))
    assert a.get(base).status_code==401
    auth.attempts.clear()
    assert b.post('/auth/login',json=dict(second,password=first['password'])).is_success
    assert b.post('/users',json=dict(account,id=uid,role='HABILITE_MARGES')).is_success
    assert login(a,credentials)==200 and a.get(base).is_success
    from pathlib import Path
    sample=next(Path('jeux_test').glob('jeu_1*.xlsx'))
    assert a.post(base,files={'file':(sample.name,sample.read_bytes())}).status_code==403
    assert a.post('/sync/run').status_code==403
    assert a.get(base,headers={'X-Account':'9999999'}).status_code==401
    assert a.get(base+'?q=%27&state=synced').json()==[]
    assert b.post('/users',json=dict(account,id=uid,role='HABILITE_MARGES',can_import=True)).is_success
    assert login(a,credentials)==200
    assert a.post(base,files={'file':(sample.name,sample.read_bytes())}).is_success
    assert not a.get('/sync/status').json()['pending']
    for i in range(11):
        code=login(a,dict(first,password='wrong'))
    assert code==429
    print('Auth, RLS, profile, history, feedback OK')


if __name__=='__main__':
    test()
