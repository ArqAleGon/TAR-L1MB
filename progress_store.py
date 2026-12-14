"""Append-only progress events with optimistic concurrency and retry deduplication."""
import sqlite3,json,datetime,math,os
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get('TAR_PROGRESS_DB',str(ROOT/'progress.sqlite3')))
ACTIVITIES=json.loads((ROOT/'dist/data/activities.json').read_text(encoding='utf-8'))
BY_ID={a['id']:a for a in ACTIVITIES}
HASH=json.loads((ROOT/'dist/data/workbook.json').read_text(encoding='utf-8'))['sha256']
class Conflict(ValueError):pass
def connect():
 c=sqlite3.connect(DB,timeout=15);c.row_factory=sqlite3.Row
 c.execute('CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT UNIQUE NOT NULL, activity_id TEXT NOT NULL, payload TEXT NOT NULL)')
 c.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)');return c
def snapshot():
 with connect() as c:
  events=[json.loads(r['payload'])|{'seq':r['seq']} for r in c.execute('SELECT * FROM events ORDER BY seq')]
  settings={r['key']:json.loads(r['value']) for r in c.execute('SELECT * FROM settings')}
 return {'events':events,'settings':{'baselineDate':'2026-08-31',**settings},'baselineHash':HASH,'revision':events[-1]['seq'] if events else 0,'serverTime':datetime.datetime.now().astimezone().isoformat()}
def configure(data):
 cutoff=str(data.get('baselineDate',''));author=str(data.get('author','')).strip()
 datetime.date.fromisoformat(cutoff)
 if cutoff>datetime.date.today().isoformat() or not author:raise ValueError('Fecha de corte y responsable válidos son obligatorios')
 with connect() as c:
  c.execute('BEGIN IMMEDIATE')
  existing=c.execute("SELECT value FROM settings WHERE key='baselineDate'").fetchone()
  if existing and json.loads(existing['value'])!=cutoff:raise Conflict('La línea base ya tiene fecha de corte. Conserva el historial antes de modificarla.')
  for key,value in {'baselineDate':cutoff,'baselineAuthor':author[:160],'baselineConfiguredAt':datetime.datetime.now().astimezone().isoformat()}.items():c.execute('INSERT OR REPLACE INTO settings VALUES (?,?)',(key,json.dumps(value)))
 return snapshot()
def append(data):
 if data.get('sourceHash')!=HASH:raise Conflict('La captura pertenece a otra versión del Excel. Conserva el respaldo y valida la línea base antes de sincronizar.')
 aid=data.get('activityId');eid=str(data.get('eventId',''));author=str(data.get('author','')).strip();note=str(data.get('note','')).strip();evidence=str(data.get('evidence','')).strip();cutoff=str(data.get('date',''));commitments=str(data.get('commitments','')).strip();blockers=str(data.get('blockers','')).strip()
 if aid not in BY_ID or not 8<len(eid)<100:raise ValueError('Actividad o identificador inválido')
 datetime.date.fromisoformat(cutoff)
 if cutoff>datetime.date.today().isoformat():raise ValueError('No se puede registrar avance en una fecha futura')
 if not author or len(author)>160 or len(note)>4000 or len(evidence)>2000 or len(commitments)>4000 or len(blockers)>4000:raise ValueError('Responsable obligatorio o texto demasiado largo')
 kind=data.get('reportKind','acumulativo')
 if kind not in ['acumulativo','parcial','restante']:raise ValueError('Tipo de avance no válido')
 try:executed=float(data.get('reportedQuantity',data.get('executed')));version=int(data.get('baseVersion',0))
 except (ValueError,KeyError,TypeError):raise ValueError('Cantidad acumulada inválida')
 if not math.isfinite(executed) or executed<0:raise ValueError('La cantidad debe ser finita y mayor o igual a cero')
 a=BY_ID[aid];total=a['length']
 if not isinstance(total,(int,float)) or total<=0:raise ValueError('Actividad sin cantidad de diseño positiva. Debe revisarse la línea base antes de registrar metros.')
 reported=executed
 if kind=='restante' and reported>total:raise ValueError('El restante no puede superar el diseño')
 with connect() as c:
  import attachments_store
  attachments_store.init(c)
  c.execute('BEGIN IMMEDIATE')
  attachments=attachments_store.resolve(c,eid,data.get('attachments',[]))
  existing=c.execute('SELECT payload,seq FROM events WHERE event_id=?',(eid,)).fetchone()
  if existing:
   saved=json.loads(existing['payload']);normalized={**saved,'reportKind':saved.get('reportKind','acumulativo'),'reportedQuantity':saved.get('reportedQuantity',saved['executed']),'attachments':saved.get('attachments',[]),'commitments':saved.get('commitments',''),'blockers':saved.get('blockers','')}
   if any(normalized.get(k)!=v for k,v in {'activityId':aid,'date':cutoff,'reportKind':kind,'reportedQuantity':reported,'attachments':attachments,'author':author,'note':note,'evidence':evidence,'commitments':commitments,'blockers':blockers,'baseVersion':version}.items()):raise Conflict('El identificador de captura ya fue utilizado con otros valores')
   return saved|{'seq':existing['seq'],'deduplicated':True}
  baseline=c.execute("SELECT value FROM settings WHERE key='baselineDate'").fetchone()
  baseline_date=json.loads(baseline['value']) if baseline else '2026-08-31'
  if cutoff<baseline_date:raise ValueError('La fecha no puede ser anterior al corte de la línea base')
  last=c.execute('SELECT payload,seq FROM events WHERE activity_id=? ORDER BY seq DESC LIMIT 1',(aid,)).fetchone()
  if (last['seq'] if last else 0)!=version:raise Conflict('La actividad cambió en el servidor. Revisa la versión actual antes de reenviar.')
  prior=json.loads(last['payload']) if last else None
  if prior and cutoff<prior['date']:raise Conflict('Existe un registro posterior. Conserva la secuencia temporal o registra una corrección en la fecha vigente.')
  previous=prior['executed'] if prior else (a['executed'] if isinstance(a['executed'],(int,float)) else 0)
  executed=previous+reported if kind=='parcial' else total-reported if kind=='restante' else reported
  if (executed<previous or executed>total) and not note:raise ValueError('Una corrección a la baja o una cantidad superior al diseño requiere justificación')
  item={'eventId':eid,'activityId':aid,'date':cutoff,'executed':executed,'reportKind':kind,'reportedQuantity':reported,'designedAtReport':total,'remaining':max(0,total-executed),'attachments':attachments,'previousExecuted':previous,'delta':executed-previous,'author':author,'note':note,'evidence':evidence,'commitments':commitments,'blockers':blockers,'baseVersion':version,'sourceHash':HASH,'receivedAt':datetime.datetime.now().astimezone().isoformat(),'sourceRow':a['sourceRow']}
  cur=c.execute('INSERT INTO events (event_id,activity_id,payload) VALUES (?,?,?)',(eid,aid,json.dumps(item,ensure_ascii=False)));item['seq']=cur.lastrowid
 return item
