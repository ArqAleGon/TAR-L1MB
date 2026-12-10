let database;
export async function db(){if(database)return database;database=await new Promise((resolve,reject)=>{const r=indexedDB.open('tar-operativo-v1',1);r.onupgradeneeded=()=>{r.result.createObjectStore('queue',{keyPath:'eventId'});r.result.createObjectStore('cache')};r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error)});return database}
async function run(store,mode,action){const d=await db();return new Promise((resolve,reject)=>{const t=d.transaction(store,mode),r=action(t.objectStore(store));t.oncomplete=()=>resolve(r?.result);t.onerror=()=>reject(t.error);t.onabort=()=>reject(t.error)})}
export const queued=()=>run('queue','readonly',s=>s.getAll());
export const enqueue=v=>run('queue','readwrite',s=>s.put(v));
export const remove=id=>run('queue','readwrite',s=>s.delete(id));
export const putCache=(key,value)=>run('cache','readwrite',s=>s.put(value,key));
export const getCache=key=>run('cache','readonly',s=>s.get(key));
