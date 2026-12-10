import os
import socket
from urllib.error import URLError
from urllib.request import urlopen
from app import create_app
from waitress import serve

app=create_app()
def main():
    host=os.getenv('HOST','127.0.0.1'); port=int(os.getenv('PORT','5080'))
    try:
        with socket.socket(socket.AF_INET) as probe:
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'): probe.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            probe.bind((host,port))
    except OSError:
        url=f'http://{host}:{port}'
        try:
            with urlopen(url,timeout=2) as response:
                response.read(4096)
            print(f'AcademicARM is already running at {url}\nOpen this address in your browser; do not start a second server.',flush=True)
        except (URLError,OSError):
            print(f'Port {port} is already in use by another program.\nChange PORT in .env or stop that program before starting AcademicARM.',flush=True)
        return
    print(f'AcademicARM: http://{host}:{port}',flush=True)
    serve(app,host=host,port=port,threads=4)

if __name__=='__main__':
    main()
