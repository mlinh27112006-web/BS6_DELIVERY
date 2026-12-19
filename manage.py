"""Quan ly co so du lieu:
   python manage.py initdb         # xoa va tao lai bang, nap du lieu mau, dat mat khau demo (demo123)
   python manage.py initdb --demo  # nhu tren, them du lieu demo phong phu (giao loi, hoan hang, COD lech, su co...)
   python manage.py upgradedb      # nang cap CSDL dang co len ban moi (khong mat du lieu)
"""
import os
import sys

from werkzeug.security import generate_password_hash

from app import create_app, load_env_file
from app import db as dbm

HERE = os.path.dirname(os.path.abspath(__file__))


def initdb(url=None, quiet=False, rich=False):
    load_env_file(os.path.join(HERE, '.env'))
    url = url or os.environ.get('DATABASE_URL', 'postgresql://postgres:postgres@localhost:5432/bookshop_bs6')
    conn = dbm.connect(url)
    for name in ('01_stub.sql', '02_schema.sql', '03_seed.sql') + (('04_demo_extra.sql',) if rich else ()):
        with open(os.path.join(HERE, 'sql', 'pg', name), encoding='utf8') as f:
            text = f.read()
        if conn.backend == 'sqlite':
            text = dbm.pg_to_sqlite(text)
            if name == '01_stub.sql':
                text = 'DROP TABLE IF EXISTS demo_credentials;' + text
        dbm.run_script(conn, text)
        if not quiet:
            print('da chay', name)
    # Bang mat khau demo (thuoc BS1 trong he thong that, chi dung de dang nhap thu)
    conn.execute('DROP TABLE IF EXISTS demo_credentials')
    conn.execute('CREATE TABLE demo_credentials (user_id INT PRIMARY KEY REFERENCES users(user_id), password_hash TEXT NOT NULL)')
    h = generate_password_hash('demo123')
    for r in conn.execute('SELECT user_id FROM users').fetchall():
        conn.execute('INSERT INTO demo_credentials(user_id, password_hash) VALUES (?, ?)', (r['user_id'], h))
    conn.close()
    if not quiet:
        print('Xong. Tai khoan demo (mat khau demo123): an, hoa (khach), kho1 (nhan vien kho), admin (quan tri)')


def upgradedb(url=None):
    """Chay cac file nang cap (idempotent) tren CSDL hien co."""
    load_env_file(os.path.join(HERE, '.env'))
    url = url or os.environ.get('DATABASE_URL', 'postgresql://postgres:postgres@localhost:5432/bookshop_bs6')
    conn = dbm.connect(url)
    dbm.apply_upgrades(conn, os.path.join(HERE, 'sql', 'pg'))
    conn.close()
    print('Da nang cap CSDL.')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'initdb':
        initdb(rich='--demo' in sys.argv)
    elif len(sys.argv) > 1 and sys.argv[1] == 'upgradedb':
        upgradedb()
    else:
        print(__doc__)
