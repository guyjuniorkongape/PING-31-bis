"""Local source only. Back up the stopped cluster before use."""
import sys
from pathlib import Path
import psycopg
from probita_commerce.db_config import required, local_host


def migrate(port, down=False):
    if port not in (55432, 55435) or local_host() != '127.0.0.1':
        raise ValueError()
    with psycopg.connect(host='127.0.0.1', port=port, dbname='probita',
                         user='probita_admin', password=required('POSTGRES_PASSWORD')) as c:
        expected = Path(__file__).parent / '.local' / ('probita' if port==55432 else 'verify05')
        if Path(c.execute('SHOW data_directory').fetchone()[0]).resolve()!=expected.resolve():
            raise RuntimeError('Cluster inattendu')
        c.execute('SET LOCAL search_path=public,pg_catalog')
        c.execute('SELECT pg_advisory_xact_lock(505005)')
        version = c.execute("""SELECT obj_description(to_regclass('public.local_sessions'),'pg_class'),
                            to_regclass('public.sync_outbox')""").fetchone()
        if not version[1] or version[0] not in (None, 'PROBITA V0.5 local'):
            raise RuntimeError('Schéma incompatible')
        if bool(version[0]) != down:
            return 'Déjà appliqué'
        path = Path(__file__).parent / 'database' / ('v05_down.sql' if down else 'v05.sql')
        c.execute(path.read_text(encoding='utf8'))
    return 'V0.5 annulée' if down else 'V0.5 appliquée'


if __name__ == '__main__':
    if sys.argv[1:] not in (['up'], ['down']):
        sys.exit('migrate05.py up | down')
    print(migrate(55432, sys.argv[1]=='down'))
