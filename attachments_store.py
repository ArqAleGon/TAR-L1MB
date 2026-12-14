"""Evidence files held outside the publication tree; linked by immutable event IDs."""
import json,hashlib,re,os,mimetypes
from pathlib import Path
import progress_store as progress
ROOT=Path(os.environ.get('TAR_ATTACHMENTS_DIR',str(Path(__file__).resolve().parent/'attachments')))
EXT={'pdf','xlsx','xls','csv','txt','json','png','jpg','jpeg','webp','gif','dwg','dxf'}
def init(c):c.execute('CREATE TABLE IF NOT EXISTS attachments(id TEXT PRIMARY KEY,event_id TEXT NOT NULL,name TEXT NOT NULL,size INTEGER NOT NULL,sha256 TEXT NOT NULL)')
def upload(event_id,aid,name,content,expected):
 if not re.fullmatch(r'[\w-]{9,99}',event_id) or not re.fullmatch(r'[\w-]{9,99}',aid) or len(name)>240 or re.search(r'[\x00-\x1f/\\]',name) or name.rsplit('.',1)[-1].lower() not in EXT:raise ValueError('Anexo no válido')
 if not 0<len(content)<=20*1048576:raise ValueError('Máximo 20 MB por anexo')
 digest=hashlib.sha256(content).hexdigest()
 if digest!=expected:raise ValueError('El anexo no supera la comprobación de integridad')
 with progress.connect() as c:
  init(c);c.execute('BEGIN IMMEDIATE');old=c.execute('SELECT * FROM attachments WHERE id=?',(aid,)).fetchone()
  if old:
   if old['event_id']!=event_id or old['sha256']!=digest or old['name']!=name:raise progress.Conflict('Anexo existente con otros valores')
   return dict(id=aid,name=name,size=len(content),sha256=digest)
  if c.execute('SELECT seq FROM events WHERE event_id=?',(event_id,)).fetchone():raise progress.Conflict('Registro ya cerrado')
  n,total=c.execute('SELECT COUNT(*),COALESCE(SUM(size),0) FROM attachments WHERE event_id=?',(event_id,)).fetchone()
  if n>=10 or total+len(content)>50*1048576:raise ValueError('Máximo 10 anexos y 50 MB por registro')
  ROOT.mkdir(exist_ok=True);(ROOT/aid).write_bytes(content)
  c.execute('INSERT INTO attachments VALUES(?,?,?,?,?)',(aid,event_id,name,len(content),digest))
 return dict(id=aid,name=name,size=len(content),sha256=digest)
def resolve(c,event_id,items):
 init(c)
 if not isinstance(items,list) or len(items)>10 or len({a.get('id') for a in items})!=len(items):raise ValueError('Lista de anexos no válida')
 result=[]
 for a in items:
  r=c.execute('SELECT * FROM attachments WHERE id=? AND event_id=?',(a.get('id'),event_id)).fetchone()
  if not r or not (ROOT/r['id']).is_file():raise progress.Conflict('Anexo no cargado o ajeno al registro')
  result.append(dict(id=r['id'],name=r['name'],size=r['size'],sha256=r['sha256']))
 return result
def get(aid):
 with progress.connect() as c:
  init(c);r=c.execute('SELECT * FROM attachments WHERE id=?',(aid,)).fetchone()
 return (ROOT/aid,r['name']) if r else None
