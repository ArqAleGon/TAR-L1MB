import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import worker from './dist/server/index.js';import {createDB} from './db-test-adapter.mjs';
const hash=JSON.parse(fs.readFileSync('public/data/workbook.json')).sha256;
const event={eventId:'qa-web-event-0001',activityId:'row-2',date:'2026-09-01',executed:10,author:'QA',note:'',evidence:'Prueba aislada',baseVersion:0,sourceHash:hash};
const env=()=>({DB:createDB(),TAR_EDITOR_EMAILS:'owner@example.test'});
const req=(data,identity=true,email='owner@example.test')=>new Request('https://example.test/api/progress',{method:'POST',headers:{'Content-Type':'application/json','Origin':'https://example.test',...(identity?{'oai-authenticated-user-id':'qa-owner','oai-authenticated-user-email':email}:{})},body:JSON.stringify(data)});
test('public reads and authorization',async()=>{const e=env();assert.equal((await worker.fetch(new Request('https://example.test/api/progress'),e)).status,200);assert.equal((await worker.fetch(req(event,false),e)).status,401);assert.equal((await worker.fetch(req(event,true,'other@example.test'),e)).status,403);const spoof=req(event);spoof.headers.set('Origin','https://elsewhere.test');assert.equal((await worker.fetch(spoof,e)).status,403);e.DB.close()});
test('append, deduplicate, conflict, date and quantity guards',async()=>{const e=env();let r=await worker.fetch(req(event),e);assert.equal(r.status,200);let saved=await r.json();assert.equal(saved.delta,10);assert.equal((await worker.fetch(req(event),e)).status,200);assert.equal((await worker.fetch(req({...event,executed:11}),e)).status,409);assert.equal((await worker.fetch(req({...event,eventId:'qa-web-event-0002'}),e)).status,409);assert.equal((await worker.fetch(req({...event,eventId:'qa-web-event-0003',baseVersion:saved.seq,executed:5}),e)).status,400);assert.equal((await worker.fetch(req({...event,eventId:'qa-web-event-0004',date:'2026-08-30'}),e)).status,400);assert.equal((await worker.fetch(req({...event,eventId:'qa-web-event-0005',activityId:'row-4'}),e)).status,400);const snap=await (await worker.fetch(new Request('https://example.test/api/progress'),e)).json();assert.equal(snap.events.length,1);assert.equal(snap.settings.baselineDate,'2026-08-31');e.DB.close()});
test('concurrent writes preserve optimistic version',async()=>{const e=env();const results=await Promise.all([worker.fetch(req(event),e),worker.fetch(req({...event,eventId:'qa-web-race-0002',executed:12}),e)]);assert.deepEqual(results.map(r=>r.status).sort(),[200,409]);const snap=await (await worker.fetch(new Request('https://example.test/api/progress'),e)).json();assert.equal(snap.events.length,1);e.DB.close()});

test('partial is applied once; remaining preserves design and raw input',async()=>{
 const e=env(),design=JSON.parse(fs.readFileSync('public/data/activities.json')).find(a=>a.id==='row-2').length;
 const a=await (await worker.fetch(req(event),e)).json();
 const partial={...event,eventId:'qa-partial-event-0002',baseVersion:a.seq,reportKind:'parcial',reportedQuantity:5};
 const b=await (await worker.fetch(req(partial),e)).json();assert.equal(b.executed,15);assert.equal(b.delta,5);
 assert.equal((await (await worker.fetch(req(partial),e)).json()).executed,15);
 const c=await (await worker.fetch(req({...event,eventId:'qa-remaining-event-0003',baseVersion:b.seq,reportKind:'restante',reportedQuantity:design-20}),e)).json();
 assert.equal(c.executed,20);assert.equal(c.remaining,design-20);assert.equal(c.designedAtReport,design);assert.equal(c.reportedQuantity,design-20);
 assert.equal((await worker.fetch(req({...event,eventId:'qa-removed-kind-0004',reportKind:'totalizado'}),e)).status,400);
 assert.equal((await worker.fetch(req({...event,eventId:'qa-bad-remaining-0005',reportKind:'restante',reportedQuantity:design+1}),e)).status,400);e.DB.close();
});

test('commitments and blockers persist, retry safely and validate length',async()=>{
 const e=env(),data={...event,commitments:'Entregar acta\nResponsable: coordinación',blockers:'Pendiente permiso <red>'};
 const response=await worker.fetch(req(data),e);assert.equal(response.status,200);const saved=await response.json();
 assert.equal(saved.commitments,data.commitments);assert.equal(saved.blockers,data.blockers);
 const snap=await (await worker.fetch(new Request('https://example.test/api/progress'),e)).json();assert.equal(snap.events[0].commitments,data.commitments);
 assert.equal((await (await worker.fetch(req(data),e)).json()).deduplicated,true);
 assert.equal((await worker.fetch(req({...data,blockers:'Contenido diferente'}),e)).status,409);
 for(const field of ['commitments','blockers'])assert.equal((await worker.fetch(req({...data,[field]:'x'.repeat(4001)}),e)).status,400);
 e.DB.close();
});
test('legacy records without follow-up fields remain retryable',async()=>{
 const e=env(),saved=await (await worker.fetch(req(event),e)).json();delete saved.commitments;delete saved.blockers;
 await e.DB.prepare('UPDATE events SET payload=? WHERE event_id=?').bind(JSON.stringify(saved),event.eventId).run();
 assert.equal((await (await worker.fetch(req(event),e)).json()).deduplicated,true);e.DB.close();
});
test('evidence integrity, event ownership, public linking and byte ranges',async()=>{
 const e=env(),objects=new Map();e.BUCKET={async put(k,b,o){objects.set(k,{bytes:new Uint8Array(b),...o})},async head(k){const o=objects.get(k);return o?{size:o.bytes.length}:null},async get(k,{range}){return {body:objects.get(k).bytes.slice(range.offset,range.offset+range.length)}}};
 const bytes=new TextEncoder().encode('Evidencia de avance'),sha=Buffer.from(await crypto.subtle.digest('SHA-256',bytes)).toString('hex');
 const upload=(hash=sha,auth=true)=>new Request('https://example.test/api/attachments/'+event.eventId+'/qa-attachment-0001?name=evidencia.txt',{method:'POST',headers:{Origin:'https://example.test','Content-Length':String(bytes.length),'X-Content-SHA256':hash,...(auth?{'oai-authenticated-user-id':'qa-owner','oai-authenticated-user-email':'owner@example.test'}:{})},body:bytes});
 assert.equal((await worker.fetch(upload(sha,false),e)).status,401);assert.equal((await worker.fetch(upload('bad'),e)).status,400);
 const meta=await (await worker.fetch(upload(),e)).json();assert.equal(meta.sha256,sha);
 const file=()=>new Request('https://example.test/api/attachments/'+meta.id);
 assert.equal((await worker.fetch(file(),e)).status,404);
 assert.equal((await worker.fetch(req({...event,eventId:'qa-foreign-event-0002',attachments:[meta]}),e)).status,409);
 const saved=await (await worker.fetch(req({...event,attachments:[meta]}),e)).json();assert.equal(saved.attachments[0].id,meta.id);
 assert.equal(await (await worker.fetch(file(),e)).text(),'Evidencia de avance');
 const ranged=file();ranged.headers.set('Range','bytes=0-3');const response=await worker.fetch(ranged,e);assert.equal(response.status,206);assert.equal(await response.text(),'Evid');
 assert.equal((await worker.fetch(upload(),e)).status,200);e.DB.close();
});
