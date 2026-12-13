"""Chay web: python run.py
O che do demo (DEMO_MODE=1, mac dinh) lenh nay tu bat luon SPX gia lap o cong 5001 (thu muc spx_sim),
nen menu kho "SPX gia lap" mo duoc ngay. Tat bang SPX_SIM_AUTOSTART=0 neu muon tu chay spx_sim/server.py."""
import atexit
import os
import socket
import subprocess
import sys

from app import create_app

app = create_app()


def _port_free(port):
    with socket.socket() as s:
        return s.connect_ex(('127.0.0.1', port)) != 0


def _start_spx_sim():
    """Bat SPX gia lap (app doc lap) neu o che do demo va cong 5001 con trong."""
    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true':          # tien trinh con cua reloader: bo qua
        return None
    if not app.config['DEMO_MODE'] or os.environ.get('SPX_SIM_AUTOSTART', '1') == '0' or not _port_free(5001):
        return None
    here = os.path.dirname(os.path.abspath(__file__))
    proc = subprocess.Popen([sys.executable, 'server.py'], cwd=os.path.join(here, 'spx_sim'))
    atexit.register(lambda: proc.poll() is None and proc.terminate())
    return proc


if __name__ == '__main__':
    sim = _start_spx_sim()
    if os.environ.get('WERKZEUG_RUN_MAIN') != 'true':
        print('=' * 64)
        print('  HE THONG GIAO HANG BS6 DA KHOI DONG:')
        print('  - Cong Khach hang (Dang nhap / Dang ky): http://127.0.0.1:5000/login')
        print('  - Cong Nhan vien & Quan tri (Noi bo):    http://127.0.0.1:5000/staff/login')
        print('  - Tra cuu van don cong khai:             http://127.0.0.1:5000/track')
        if sim:
            print('  - SPX gia lap (ben thu ba, chay rieng):  http://127.0.0.1:5001')
        print('=' * 64)
    app.run(debug=os.environ.get('FLASK_DEBUG', '0') == '1')
