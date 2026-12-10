import os
import socket
from app import create_app
from waitress import serve

app=create_app()
if __name__=='__main__':
    host=os.getenv('HOST','127.0.0.1'); port=int(os.getenv('PORT','5080'))
    try:
        with socket.socket(socket.AF_INET) as probe:
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'): probe.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            probe.bind((host,port))
    except OSError:
        raise SystemExit(f'Port {port} is busy. Stop the previous server before starting.')
    print(f'AcademicARM: http://{host}:{port}',flush=True)
    serve(app,host=host,port=port,threads=4)
