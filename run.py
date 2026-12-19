"""Chay web: python run.py
O che do demo (DEMO_MODE=1, mac dinh) menu kho co muc "SPX gia lap" de gui su kien giao hang cho van don."""
import os

from app import create_app

app = create_app()

if __name__ == '__main__':
    if os.environ.get('WERKZEUG_RUN_MAIN') != 'true':
        print('=' * 64)
        print('  HE THONG GIAO HANG BS6 DA KHOI DONG:')
        print('  - Cong Khach hang (Dang nhap / Dang ky): http://127.0.0.1:5000/login')
        print('  - Cong Nhan vien & Quan tri (Noi bo):    http://127.0.0.1:5000/staff/login')
        print('  - Tra cuu van don cong khai:             http://127.0.0.1:5000/track')
        if app.config['DEMO_MODE']:
            print('  - SPX gia lap (demo, dung chung van don):  http://127.0.0.1:5000/spx/')
        print('=' * 64)
    app.run(debug=os.environ.get('FLASK_DEBUG', '0') == '1')
