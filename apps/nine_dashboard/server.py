import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from common import CASES, CLIENT, HOST, PORT, ROOT, model, verify
import control

TOKEN=secrets.token_urlsafe(32)
ORIGIN=f'http://{HOST}:{PORT}'
checks={}
def watch_models():
    seen={}
    while True:
        for case in CASES:
            try:
                p=model(case)/'model.safetensors'
                st=p.stat()
                sig=(st.st_size,st.st_mtime_ns)
                if seen.get(case)==sig: continue
                checks[case]='SHA 확인 중'
                verify(case)
                seen[case]=sig
                checks[case]='확인'
            except (OSError,ValueError) as exc:
                checks[case]='SHA 불일치 또는 복사 중' if p.exists() else '모델 대기'
                if p.exists(): seen[case]=sig
        time.sleep(3)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def respond(self,status,data,mime='application/json'):
        if mime=='application/json': data=json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        try: self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError): pass
    def allowed(self):
        return self.client_address[0] in {CLIENT,HOST} and self.headers.get('Host')==f'{HOST}:{PORT}'
    def do_GET(self):
        if not self.allowed(): return self.respond(403,{})
        if self.path=='/': return self.respond(200,(ROOT/'index.html').read_bytes().replace(b'__TOKEN__',TOKEN.encode()),'text/html')
        if self.path=='/state': return self.respond(200,dict(cases=CASES,checks=checks.copy(),state=control.status()))
        if self.path=='/images': return self.respond(200,control.status(images=True))
        return self.respond(404,{})
    def do_POST(self):
        if not self.allowed() or self.headers.get('Origin')!=ORIGIN or self.headers.get('X-Dashboard-Token')!=TOKEN:
            return self.respond(403,{'error':'출처 확인 실패'})
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=2048: raise ValueError('요청 크기 오류')
            args=json.loads(self.rfile.read(size))
            if self.path=='/check': result=control.check(args['case'],args['mode'])
            elif self.path=='/start': result=control.start(args['case'],args['mode'],args['token'],args['confirmed'])
            elif self.path=='/stop': result=control.stop()
            else: return self.respond(404,{})
            self.respond(200,result)
        except Exception as e: self.respond(409,{'error':str(e)})
if __name__=='__main__':
    server=ThreadingHTTPServer((HOST,PORT),Handler)
    threading.Thread(target=watch_models,daemon=True).start()
    print(ORIGIN,flush=True)
    server.serve_forever()
