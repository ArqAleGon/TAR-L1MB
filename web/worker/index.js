const baseline=/*BASELINE*/{};
const cutoff='2026-08-31';
const json=(value,status=200)=>Response.json(value,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
function fail(message,status=400){throw Object.assign(new Error(message),{status})}
function identity(request,env){
 const id=request.headers.get('oai-authenticated-user-id'),email=request.headers.get('oai-authenticated-user-email');
 const allowed=(env.TAR_EDITOR_EMAILS||'').toLowerCase().split(',').map(v=>v.trim());
 return {signedIn:!!(id&&email),canWrite:!!(id&&email&&allowed.includes(email.toLowerCase())),id,email};
}
function authorize(request,env){
 const who=identity(request,env);
 if(!who.signedIn)fail('Inicia sesión para sincronizar. La captura permanece guardada en este dispositivo.',401);
 if(!who.canWrite)fail('Esta cuenta tiene acceso de consulta. La captura permanece en el dispositivo.',403);
 if(request.headers.get('Origin')!==new URL(request.url).origin)fail('Origen no permitido',403);
 return who;
}
async function body(request){
 if(!request.headers.get('Content-Type')?.startsWith('application/json'))fail('Se requiere JSON',415);
 const text=await request.text();if(text.length>32000)fail('Registro demasiado grande',413);
 try{return JSON.parse(text)}catch{fail('JSON no válido')}
}
async function snapshot(db){
 const {results}=await db.prepare('SELECT seq,payload FROM events ORDER BY seq').all();
 const events=results.map(r=>({...JSON.parse(r.payload),seq:r.seq}));
 return {events,settings:{baselineDate:cutoff},baselineHash:baseline.hash,revision:events.at(-1)?.seq||0,serverTime:new Date().toISOString()};
}
function validate(data){
 if(data.sourceHash!==baseline.hash)fail('La captura pertenece a otra versión del Excel.',409);
 const activity=baseline.activities.find(a=>a.id===data.activityId);
 if(!activity||typeof data.eventId!=='string'||data.eventId.length<9||data.eventId.length>99)fail('Actividad o identificador no válido');
 const date=String(data.date||''),today=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Bogota',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
 if(!/^\d{4}-\d{2}-\d{2}$/.test(date)||!Number.isFinite(Date.parse(date))||new Date(date).toISOString().slice(0,10)!==date||date<cutoff||date>today)fail('Fecha fuera del intervalo de seguimiento');
 const executed=data.reportedQuantity??data.executed,version=data.baseVersion,reportKind=data.reportKind||'acumulativo';if(!['acumulativo','parcial','restante'].includes(reportKind))fail('Tipo de avance no válido');if(reportKind==='restante'&&executed>activity.length)fail('El restante no puede superar el diseño');
 if(typeof executed!=='number'||!Number.isFinite(executed)||executed<0||!Number.isInteger(version)||version<0)fail('Cantidad o versión no válida');
 if(!(activity.length>0))fail('Actividad sin cantidad de diseño positiva');
 const author=String(data.author||'').trim(),note=String(data.note||'').trim(),evidence=String(data.evidence||'').trim(),commitments=String(data.commitments||'').trim(),blockers=String(data.blockers||'').trim();
 if(!author||author.length>160||note.length>4000||evidence.length>2000||commitments.length>4000||blockers.length>4000)fail('Responsable obligatorio o texto demasiado largo');
 return {activity,event:{eventId:data.eventId,activityId:activity.id,date,executed,reportedQuantity:executed,reportKind,author,note,evidence,commitments,blockers,baseVersion:version,sourceHash:baseline.hash,attachments:data.attachments||[]}};
}
function duplicate(row,event){const saved=JSON.parse(row.payload),normalized={...saved,reportedQuantity:saved.reportedQuantity??saved.executed,reportKind:saved.reportKind||'acumulativo',attachments:saved.attachments||[],commitments:saved.commitments||'',blockers:saved.blockers||''};if(Object.entries(event).some(([k,v])=>k!=='executed'&&JSON.stringify(normalized[k])!==JSON.stringify(v)))fail('El identificador de captura ya tiene otros valores.',409);return {...saved,seq:row.seq,deduplicated:true}}
async function append(db,data,who){
 const {activity,event}=validate(data);
 const existing=await db.prepare('SELECT seq,payload FROM events WHERE event_id=?').bind(event.eventId).first();
 if(existing)return duplicate(existing,event);
 const last=await db.prepare('SELECT seq,payload FROM events WHERE activity_id=? ORDER BY seq DESC LIMIT 1').bind(activity.id).first();
 if((last?.seq||0)!==event.baseVersion)fail('La actividad cambió. Revisa el acumulado antes de reenviar.',409);
 const prior=last?JSON.parse(last.payload):null;
 if(prior&&event.date<prior.date)fail('Existe un registro posterior; conserva la secuencia temporal.',409);
 const previous=prior?.executed??(Number(activity.executed)||0);
 event.executed=event.reportKind==='parcial'?previous+event.reportedQuantity:event.reportKind==='restante'?activity.length-event.reportedQuantity:event.reportedQuantity;
 if((event.executed<previous||event.executed>activity.length)&&!event.note)fail('Una corrección a la baja o sobrecantidad requiere justificación');
 const saved={...event,designedAtReport:activity.length,remaining:Math.max(0,activity.length-event.executed),previousExecuted:previous,delta:event.executed-previous,sourceRow:activity.sourceRow,receivedAt:new Date().toISOString(),actorId:who.id};
 const result=await db.prepare('INSERT OR IGNORE INTO events(event_id,activity_id,payload) SELECT ?,?,? WHERE COALESCE((SELECT MAX(seq) FROM events WHERE activity_id=?),0)=?').bind(event.eventId,activity.id,JSON.stringify(saved),activity.id,event.baseVersion).run();
 const actual=await db.prepare('SELECT seq,payload FROM events WHERE event_id=?').bind(event.eventId).first();
 if(!actual)fail('La actividad cambió durante la sincronización; revisa el acumulado.',409);
 return result.meta.changes?{...saved,seq:actual.seq}:duplicate(actual,event);
}
async function reviews(db){const {results}=await db.prepare('SELECT payload FROM reviews ORDER BY seq').all();const history=results.map(r=>JSON.parse(r.payload)),values={};for(const r of history)values[r.documentId]=r;return {reviews:values,history}}
export default {async fetch(request,env){
 try{
 const url=new URL(request.url),path=url.pathname;
 const upload=path.match(/^\/api\/attachments\/([\w-]+)\/([\w-]+)$/),file=path.match(/^\/api\/attachments\/([\w-]+)$/),original=path.match(/^\/api\/import-original\/([\w-]+)$/);
 if(upload&&request.method==='POST')return await uploadEvidence(request,env,upload[1],upload[2]);
 if(file&&['GET','HEAD'].includes(request.method))return await evidenceRoute(request,env,file[1]);
 if(original)return await importOriginal(request,env,original[1]);
 if(path.startsWith('/api/import-cad/'))return await importCAD(request,env,path.slice('/api/import-cad/'.length));
 if(path.startsWith('/data/cad-previews/')){const asset=baseline.cadAssets.find(a=>a.path===path.slice('/data/cad-previews/'.length));if(!asset)return json({error:'Vista no encontrada'},404);return await serveObject(request,env,'cad/'+asset.path,asset.path,asset.path.endsWith('.json')?'application/json':'application/octet-stream');}
 if(path==='/api/session'){
  const who=identity(request,env);return json({hosted:true,signedIn:who.signedIn,canWrite:who.canWrite,email:who.email||null,signInUrl:'/signin-with-chatgpt?return_to=%2F%23seguimiento',signOutUrl:'/signout-with-chatgpt?return_to=%2F%23seguimiento'});
 }
 if(path==='/api/health')return json({ok:true,hosted:true,sourceAvailable:false,documents:baseline.documentIds.length});
 if(path==='/api/progress'&&request.method==='GET')return json(await snapshot(env.DB));
 if(path==='/api/state'&&request.method==='GET')return json(await reviews(env.DB));
 if(request.method==='POST'&&path==='/api/progress'){const who=authorize(request,env),data=await body(request);data.attachments=await resolveEvidence(env,data,who);return json(await append(env.DB,data,who))}
 if(request.method==='POST'&&path==='/api/review'){
  const who=authorize(request,env),d=await body(request),ue=String(d.ue||''),note=String(d.note||''),evidence=String(d.evidence||'');
  if(!baseline.documentIds.includes(d.documentId)||!['Pendiente','En revisión','Revisado','Con observaciones'].includes(d.status))fail('Documento o estado no válido');
  if(ue&&(!baseline.ues.includes(ue)||!evidence.trim()))fail('UE válida y evidencia obligatorias');
  if(note.length>4000||evidence.length>4000)fail('Texto demasiado largo');
  const item={documentId:d.documentId,status:d.status,ue,note,evidence,updatedAt:new Date().toISOString(),actorId:who.id,linkType:ue?'Vínculo manual documentado':'Sin vínculo espacial'};
  await env.DB.prepare('INSERT INTO reviews(document_id,payload) VALUES(?,?)').bind(item.documentId,JSON.stringify(item)).run();return json(item);
 }
 if(path.startsWith('/api/'))return json({error:'Ruta no disponible'},404);
 if(path.startsWith('/source/')){const doc=baseline.documents.find(d=>d.id===path.slice(8)&&d.publishOriginal);if(!doc)return json({error:'Consulta la vista CAD incorporada. El original de este formato permanece en la instalación local.'},404);return await serveObject(request,env,'original/'+doc.id,doc.name,attachmentTypes[doc.format.toLowerCase()]);}
 if(!['GET','HEAD'].includes(request.method))return json({error:'Método no permitido'},405);
 return env.ASSETS.fetch(request);
 }catch(error){return json({error:error.status?error.message:'No se pudo completar la operación. Conserva la captura y vuelve a intentar.'},error.status||500)}
}};
