const attachmentTypes={pdf:'application/pdf',xlsx:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',xls:'application/vnd.ms-excel',csv:'text/csv; charset=utf-8',txt:'text/plain; charset=utf-8',json:'text/plain; charset=utf-8',png:'image/png',jpg:'image/jpeg',jpeg:'image/jpeg',webp:'image/webp',gif:'image/gif',dwg:'application/octet-stream',dxf:'text/plain; charset=utf-8'};
const attachmentMeta=r=>({id:r.id,name:r.name,size:r.size,type:r.mime,sha256:r.sha256});
async function uploadEvidence(request,env,eventId,id){
 const who=authorize(request,env),url=new URL(request.url),name=url.searchParams.get('name')||'',mime=attachmentTypes[name.split('.').pop().toLowerCase()];
 if(!/^[\w-]{9,99}$/.test(eventId)||!/^[\w-]{9,99}$/.test(id)||!mime||name.length>240||/[\x00-\x1f/\\]/.test(name))fail('Nombre, formato o identificador de anexo no válido');
 const existing=await env.DB.prepare('SELECT * FROM attachments WHERE id=?').bind(id).first();
 if(existing){if(existing.owner_id!==who.id||existing.event_id!==eventId||existing.sha256!==request.headers.get('X-Content-SHA256')||existing.name!==name)fail('El identificador de anexo ya existe con otros valores',409);return json(attachmentMeta(existing))}
 if(await env.DB.prepare('SELECT seq FROM events WHERE event_id=?').bind(eventId).first())fail('El registro ya está cerrado; conserva su evidencia original',409);
 const size=Number(request.headers.get('Content-Length'));if(!size||size>20*1048576)fail('Máximo 20 MB por anexo',413);
 const totals=await env.DB.prepare('SELECT COUNT(*) AS n,COALESCE(SUM(size),0) AS total FROM attachments WHERE event_id=? AND owner_id=?').bind(eventId,who.id).first();if(totals.n>=10||totals.total+size>50*1048576)fail('Máximo 10 anexos y 50 MB por captura',413);
 const bytes=await request.arrayBuffer();if(bytes.byteLength!==size)fail('Tamaño del anexo incompleto');
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');if(hash!==request.headers.get('X-Content-SHA256'))fail('La integridad del anexo no coincide');
 await env.BUCKET.put('evidence/'+id,bytes,{httpMetadata:{contentType:mime},sha256:hash});
 await env.DB.prepare('INSERT INTO attachments(id,event_id,owner_id,name,size,mime,sha256) VALUES(?,?,?,?,?,?,?)').bind(id,eventId,who.id,name,size,mime,hash).run();
 return json({id,name,size,type:mime,sha256:hash});
}
async function resolveEvidence(env,data,who){const list=data.attachments||[];if(!Array.isArray(list)||list.length>10)fail('Lista de anexos no válida');const ids=new Set(),result=[];for(const item of list){if(ids.has(item.id))fail('Anexo duplicado');ids.add(item.id);const row=await env.DB.prepare('SELECT * FROM attachments WHERE id=?').bind(item.id).first();if(!row||row.owner_id!==who.id||row.event_id!==data.eventId)fail('Anexo no cargado o ajeno a este registro',409);result.push(attachmentMeta(row))}return result}
async function serveObject(request,env,key,name,mime){
 const head=await env.BUCKET.head(key);if(!head)return json({error:'Archivo aún no disponible en el alojamiento'},404);const range=request.headers.get('Range');let offset=0,length=head.size,status=200;
 if(range){const m=range.match(/^bytes=(\d*)-(\d*)$/);if(!m||(!m[1]&&!m[2]))return new Response(null,{status:416,headers:{'Content-Range':`bytes */${head.size}`}});offset=m[1]?Number(m[1]):Math.max(0,head.size-Number(m[2]));const end=m[1]&&m[2]?Math.min(head.size-1,Number(m[2])):head.size-1;length=end-offset+1;if(offset>=head.size||length<=0)return new Response(null,{status:416,headers:{'Content-Range':`bytes */${head.size}`}});status=206}
 const headers={'Content-Type':mime,'Content-Length':String(length),'Accept-Ranges':'bytes','X-Content-Type-Options':'nosniff','Cache-Control':'private, no-cache','Content-Disposition':`${new URL(request.url).searchParams.has('download')?'attachment':'inline'}; filename*=UTF-8''${encodeURIComponent(name)}`};if(status===206)headers['Content-Range']=`bytes ${offset}-${offset+length-1}/${head.size}`;
 if(request.method==='HEAD')return new Response(null,{status,headers});const obj=await env.BUCKET.get(key,{range:{offset,length}});return new Response(obj.body,{status,headers});
}
async function evidenceRoute(request,env,id){const row=await env.DB.prepare('SELECT * FROM attachments WHERE id=?').bind(id).first();if(!row)return json({error:'Anexo no encontrado'},404);const event=await env.DB.prepare('SELECT payload FROM events WHERE event_id=?').bind(row.event_id).first();const linked=event&&JSON.parse(event.payload).attachments?.some(a=>a.id===id);const who=identity(request,env);if(!linked&&!(who.canWrite&&who.id===row.owner_id))return json({error:'Anexo pendiente de vinculación'},404);return serveObject(request,env,'evidence/'+id,row.name,row.mime)}
async function importOriginal(request,env,id){
 if(!env.TAR_IMPORT_KEY||request.headers.get('Authorization')!=='Bearer '+env.TAR_IMPORT_KEY)fail('Acceso no autorizado',403);
 const doc=baseline.documents.find(d=>d.id===id&&d.publishOriginal);if(!doc)fail('Documento fuera del inventario de publicación',404);
 if(request.method==='HEAD'){const head=await env.BUCKET.head('original/'+id);return new Response(null,{status:head?.customMetadata?.sha256===doc.sha256?200:404})}
 if(request.method!=='PUT')fail('Método no permitido',405);
 if(Number(request.headers.get('Content-Length'))!==doc.size)fail('Tamaño de origen no válido',400);
 await env.BUCKET.put('original/'+id,request.body,{sha256:doc.sha256,httpMetadata:{contentType:attachmentTypes[doc.format.toLowerCase()]||'application/octet-stream'},customMetadata:{sha256:doc.sha256}});return json({id,size:doc.size,sha256:doc.sha256});
}

async function importCAD(request,env,name){
 if(!env.TAR_IMPORT_KEY||request.headers.get('Authorization')!=='Bearer '+env.TAR_IMPORT_KEY)fail('Acceso no autorizado',403);
 const asset=baseline.cadAssets.find(a=>a.path===name);if(!asset)fail('Vista fuera del inventario',404);
 if(request.method==='HEAD'){const head=await env.BUCKET.head('cad/'+name);return new Response(null,{status:head?.customMetadata?.sha256===asset.sha256?200:404})}
 if(request.method!=='PUT')fail('Método no permitido',405);
 if(Number(request.headers.get('Content-Length'))!==asset.size)fail('Tamaño incorrecto');
 await env.BUCKET.put('cad/'+name,request.body,{sha256:asset.sha256,customMetadata:{sha256:asset.sha256},httpMetadata:{contentType:name.endsWith('.json')?'application/json':'application/octet-stream'}});return json({name,size:asset.size});
}
