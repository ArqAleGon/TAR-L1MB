"""Read-only source inventory and web derivatives. Original files are never modified."""
from pathlib import Path
from collections import Counter
import json,gzip,struct,hashlib,datetime,re,shutil,os,sqlite3
import openpyxl
HERE=Path(__file__).resolve().parent
CONFIG=json.loads((HERE/'config.local.json').read_text(encoding='utf-8'))
SOURCE=Path(os.environ.get('TAR_SOURCE_ROOT',CONFIG['sourceRoot']))
BASE=Path(CONFIG['mapBaseFolder'])
OUT=HERE/'dist'; (OUT/'data').mkdir(parents=True,exist_ok=True); (OUT/'assets').mkdir(exist_ok=True)
def write(name,value): (OUT/'data'/name).write_text(json.dumps(value,ensure_ascii=False,default=str),encoding='utf-8')
def signature(p):return hashlib.sha256(p.read_bytes()).hexdigest()
docs=[];excluded=[]
allowed={'.pdf','.dwg','.dxf','.xlsx','.shp','.rar','.png','.jpg','.jpeg','.txt','.csv','.docx','.pptx','.kml','.geojson','.mp4'}
for p in sorted(SOURCE.rglob('*')):
 if not p.is_file():continue
 rel=p.relative_to(SOURCE).as_posix();stat=p.stat()
 item=dict(id=hashlib.sha256(rel.encode()).hexdigest()[:20],name=p.name,path=rel,size=stat.st_size,modified=datetime.datetime.fromtimestamp(stat.st_mtime).isoformat(),format=p.suffix[1:].upper())
 if p.suffix.lower() not in allowed:excluded.append(item);continue
 item['phase']='FASE I' if rel.startswith('Fase I/') else 'FASE II' if rel.startswith('Fase II/') else 'BASE GEOGRÁFICA'
 item['group']=next((a for a in p.relative_to(SOURCE).parts if a.startswith('EAB-')),'Seguimiento de redes' if p.suffix=='.xlsx' else 'Unidades de Ejecución')
 item['folder']=str(p.relative_to(SOURCE).parent).replace('\\','/')
 docs.append(item)
shpdoc=next(d for d in docs if d['format']=='SHP'); prefix=SOURCE/shpdoc['path']; dbf=prefix.with_suffix('.dbf').read_bytes()
n,header,length=struct.unpack('<IHH',dbf[4:12]);fields=[]
for i in range(32,header-1,32):fields.append((dbf[i:i+11].split(b'\0')[0].decode(),chr(dbf[i+11]),dbf[i+16]))
records=[]
for idx in range(n):
 row=dbf[header+idx*length:header+(idx+1)*length];pos=1;props={}
 for name,kind,size in fields:
  value=row[pos:pos+size].decode('utf-8',errors='replace').strip();pos+=size
  props[name]=value
 records.append(props)
raw=prefix.read_bytes();offset=100;features=[]
while offset<len(raw):
 number,words=struct.unpack('>ii',raw[offset:offset+8]);offset+=8;body=raw[offset:offset+words*2];offset+=words*2
 kind=struct.unpack('<i',body[:4])[0]
 if kind==0:continue
 if kind not in (5,15,25):raise ValueError('Unsupported shapefile geometry')
 parts,points=struct.unpack('<ii',body[36:44]);starts=list(struct.unpack('<'+'i'*parts,body[44:44+4*parts]))+[points]
 xy=[list(struct.unpack('<dd',body[44+4*parts+j*16:60+4*parts+j*16])) for j in range(points)]
 assert all(-75<x<-73 and 4<y<6 for x,y in xy),'Coordinates outside Bogota'
 rings=[xy[starts[j]:starts[j+1]] for j in range(parts)]
 props=records[number-1];props['ue']=re.sub(r'\D','',props['Name']);props['sourceRecord']=number
 features.append(dict(type='Feature',id=number,properties=props,geometry=dict(type='Polygon',coordinates=rings)))
write('ue.geojson',dict(type='FeatureCollection',features=features))
bookdoc=next(d for d in docs if d['format']=='XLSX');book=SOURCE/bookdoc['path']
if (HERE/'progress.sqlite3').exists() and (OUT/'data/workbook.json').exists():
 with sqlite3.connect(HERE/'progress.sqlite3') as connection:
  count=connection.execute('SELECT COUNT(*) FROM events').fetchone()[0]
 if count and signature(book)!=json.loads((OUT/'data/workbook.json').read_text(encoding='utf-8'))['sha256']:raise RuntimeError('Existen avances operativos sobre otra versión del Excel. Se requiere migración explícita de la línea base.')
wb=openpyxl.load_workbook(book,read_only=True,data_only=True)
sheets=[];activities=[];known={f['properties']['ue'] for f in features}
for sheet in wb:
 rows=list(sheet.values); sheets.append(dict(name=sheet.title,rows=rows))
 for rownum,row in enumerate(rows[1:],2):
  if not any(v is not None for v in row):continue
  if not row[3] or not row[12]:continue
  ue=str(int(row[3])) if isinstance(row[3],(int,float)) else str(row[3]).strip()
  activities.append(dict(id=f'row-{rownum}',sourceRow=rownum,sheet=sheet.title,section=row[0],wf=row[1],reference=row[2],ue=ue,start=row[4],finish=row[5],location=row[7],abscissa=row[8],networkType=row[9],zone=row[10],side=row[11],activity=row[12],network=row[13],operator=row[14],type=row[15],length=row[16],executed=row[17],started=row[18],actualStart=row[19],pmt=row[20],progress=row[21],notes=row[22],mapped=ue in known))
write('workbook.json',dict(documentId=bookdoc['id'],sha256=signature(book),sheets=sheets))
write('activities.json',activities)
for p,name in [(BASE/'predial-map-base.json.gz','map-base.json.gz'),(BASE/'predial-cadastre.webp','cadastre.webp'),(BASE/'assets'/'logo-metro.jpg','logo-metro.jpg'),(BASE/'assets'/'fonts'/'gotham-htf-regular.otf','gotham.otf')]:
 if not p.is_file():raise FileNotFoundError(p)
 shutil.copyfile(p,OUT/'assets'/name)
meta=dict(sourceRoot=str(SOURCE),generatedAt=datetime.datetime.now().isoformat(),documents=docs,excluded=excluded,counts=dict(Counter(d['format'] for d in docs)),phaseCounts=dict(Counter(d['phase'] for d in docs)),ueCount=len(features),activityCount=len(activities),mappedActivityCount=sum(a['mapped'] for a in activities),sourceWorkbook=bookdoc['path'],sourceWorkbookModified=bookdoc['modified'],shapeSource=shpdoc['path'],shapeSha256=signature(prefix),crs=prefix.with_suffix('.prj').read_text(),cadastreSource='MapaBaseBogota · copia local del módulo Predial; fecha de actualización no declarada',cadastreExtent=json.loads(gzip.decompress((BASE/'predial-map-base.json.gz').read_bytes()))['meta']['bbox'])
write('catalog.json',meta)
print(json.dumps({k:meta[k] for k in ['counts','phaseCounts','ueCount','activityCount','mappedActivityCount']},ensure_ascii=False))
