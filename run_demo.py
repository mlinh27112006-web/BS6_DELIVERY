"""Chay ca hai ung dung cho buoi demo:  python run_demo.py
   - Web shop (Module 6):  http://127.0.0.1:5000
   - SPX gia lap (ben thu ba): http://127.0.0.1:5001   (cung mo duoc tu menu kho: "SPX gia lap")
Nhan Ctrl+C de dung ca hai."""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    shop = subprocess.Popen([sys.executable, 'run.py'], cwd=HERE)
    sim = subprocess.Popen([sys.executable, 'server.py'], cwd=os.path.join(HERE, 'spx_sim'))
    print('Dang chay: shop http://127.0.0.1:5000 | SPX gia lap http://127.0.0.1:5001 (Ctrl+C de dung)')
    try:
        while shop.poll() is None and sim.poll() is None:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in (shop, sim):
            if p.poll() is None:
                p.terminate()


if __name__ == '__main__':
    main()
