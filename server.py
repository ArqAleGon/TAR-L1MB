"""Local document viewer. Source files are read-only and served by catalog ID."""
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlsplit,parse_qs,quote
import json,mimetypes,re,threading,datetime,argparse,os
import progress_store,attachments_store
ROOT=Path(__file__).resolve().parent;DIST=ROOT/'dist'
CAT=json.loads((DIST/'data/catalog.json').read_text(encoding='utf-8'))
CONFIG=json.loads((ROOT/'config.local.json').read_text(encoding='utf-8')) if (ROOT/'config.local.json').exists() else {}
SOURCE=Path(os.environ.get('TAR_SOURCE_ROOT',CONFIG.get('sourceRoot','__fuente_no_configurada__'))).resolve();DOCS={d['id']:d for d in CAT['documents']}
UES={f['properties']['ue'] for f in json.loads((DIST/'data/ue.geojson').read_text(encoding='utf-8'))['features']}
STATE=ROOT/'local-state.json';LOCK=threading.Lock()
def state():return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {'reviews':{},'history':[]}
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def valid_host(self):return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
 def respond(self,data,status=200,mime='application/json; charset=utf-8'):
  body=json.dumps(data,ensure_ascii=False).encode() if not isinstance(data,bytes) else data
  self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers()
  if self.command!='HEAD':self.wfile.write(body)
 def do_HEAD(self):self.do_GET()
 def do_GET(self):
  if not self.valid_host():self.send_error(403);return
  url=urlsplit(self.path);route=url.path
  if route=='/api/state':
   with LOCK:self.respond(state())
   return
  if route=='/api/health':self.respond({'ok':True,'sourceAvailable':SOURCE.is_dir(),'documents':len(DOCS)});return
  if route=='/api/progress':self.respond(progress_store.snapshot());return
  if route.startswith('/api/attachments/'):
   item=attachments_store.get(route.split('/')[-1])
   if not item:self.send_error(404);return
   self.file(item[0],name=item[1]);return
  if route.startswith('/source/'):
   doc=DOCS.get(route.split('/')[-1])
   if not doc:self.send_error(404);return
   p=(SOURCE/doc['path']).resolve()
   if not p.is_relative_to(SOURCE):self.send_error(403);return
   self.file(p,download='download' in parse_qs(url.query));return
  rel=route.lstrip('/') or 'index.html';p=(DIST/rel).resolve()
  if not p.is_relative_to(DIST.resolve()):self.send_error(403);return
  self.file(p)
 def file(self,p,download=False,name=None):
  name=name or p.name
  if not p.is_file():self.send_error(404);return
  size=p.stat().st_size;start=0;end=size-1;status=200
  request_range=self.headers.get('Range')
  if request_range:
   m=re.fullmatch(r'bytes=(\d*)-(\d*)',request_range)
   if not m or not any(m.groups()):self.send_error(416);return
   if m[1]:start=int(m[1]);end=min(int(m[2]),end) if m[2] else end
   else:start=max(0,size-int(m[2]))
   if start>=size or start>end:self.send_error(416);return
   status=206
  mime=mimetypes.guess_type(name)[0] or 'application/octet-stream'
  if p.suffix in ['.js','.mjs']:mime='text/javascript; charset=utf-8'
  if p.suffix=='.wasm':mime='application/wasm'
  if p.suffix=='.geojson':mime='application/geo+json'
  self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(end-start+1));self.send_header('Accept-Ranges','bytes');self.send_header('Cache-Control','no-cache');self.send_header('X-Content-Type-Options','nosniff')
  self.send_header('Content-Disposition',('attachment' if download else 'inline')+"; filename*=UTF-8''"+quote(name))
  if status==206:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
  self.end_headers()
  if self.command=='HEAD':return
  try:
   with p.open('rb') as f:
    f.seek(start);remaining=end-start+1
    while remaining:
     chunk=f.read(min(1024*1024,remaining))
     if not chunk:break
     self.wfile.write(chunk);remaining-=len(chunk)
  except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass
 def do_POST(self):
  if not self.valid_host() or self.headers.get('Origin')!=f'http://{self.headers.get("Host")}':self.send_error(403);return
  upload=re.fullmatch(r'/api/attachments/([\w-]+)/([\w-]+)',urlsplit(self.path).path)
  if upload:
   try:
    length=int(self.headers.get('Content-Length','0'))
    if not 0<length<=20*1048576:raise ValueError('Máximo 20 MB por anexo')
    name=parse_qs(urlsplit(self.path).query).get('name',[''])[0]
    self.respond(attachments_store.upload(upload[1],upload[2],name,self.rfile.read(length),self.headers.get('X-Content-SHA256')))
   except progress_store.Conflict as e:self.respond({'error':str(e)},409)
   except ValueError as e:self.respond({'error':str(e)},400)
   return
  if self.path not in ['/api/review','/api/progress','/api/settings'] or self.headers.get('Content-Type','').split(';')[0]!='application/json':self.send_error(400);return
  try:
   length=int(self.headers.get('Content-Length','0'))
   if not 0<length<64000:raise ValueError('Tamaño no permitido')
   data=json.loads(self.rfile.read(length))
   if self.path in ['/api/progress','/api/settings']:
    try:self.respond(progress_store.append(data) if self.path=='/api/progress' else progress_store.configure(data))
    except progress_store.Conflict as e:self.respond({'error':str(e)},409)
    return
   doc=DOCS.get(data.get('documentId'))
   if not doc:raise ValueError('Documento no válido')
   status=data.get('status');ue=data.get('ue','');note=str(data.get('note','')).strip();evidence=str(data.get('evidence','')).strip()
   if status not in ['Pendiente','En revisión','Revisado','Con observaciones']:raise ValueError('Estado no válido')
   if ue and ue not in UES:raise ValueError('UE no válida')
   if ue and not evidence:raise ValueError('Indica la evidencia de vinculación a la UE')
   if max(len(note),len(evidence))>4000:raise ValueError('Texto demasiado largo')
   item=dict(documentId=doc['id'],status=status,ue=ue,note=note,evidence=evidence,updatedAt=datetime.datetime.now().astimezone().isoformat(),linkType='Vínculo manual documentado' if ue else 'Sin vínculo espacial')
   with LOCK:
    current=state();current['reviews'][doc['id']]=item;current['history'].append(item.copy());tmp=STATE.with_suffix('.tmp');tmp.write_text(json.dumps(current,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,STATE)
   self.respond(item)
  except (ValueError,TypeError,KeyError) as e:self.respond({'error':str(e)},400)
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8794);args=parser.parse_args()
 print(f'TAR disponible en http://127.0.0.1:{args.port}',flush=True)
 ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
