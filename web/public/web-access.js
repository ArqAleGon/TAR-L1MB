const ready=()=>new Promise(resolve=>{if(document.querySelector('#dashboard'))return resolve();const o=new MutationObserver(()=>{if(document.querySelector('#dashboard')){o.disconnect();resolve()}});o.observe(document.body,{childList:true,subtree:true})});
await ready();
const banner=document.createElement('div');banner.className='web-access';banner.setAttribute('role','status');banner.style.cssText='display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:12px 18px;background:#122b3b;border:1px solid #385b70;margin-bottom:14px;font-size:13px';
document.querySelector('#dashboard').before(banner);
try{
 const response=await fetch('/api/session',{cache:'no-store'});if(!response.ok)throw Error();const access=await response.json();window.TAR_WEB_ACCESS=access;
 const text=document.createElement('span');text.textContent=access.canWrite?'Consulta web · sesión autorizada para sincronizar avances':access.signedIn?'Consulta web · esta cuenta tiene acceso de lectura':'Consulta pública · inicia sesión para sincronizar avances';banner.append(text);
 const link=document.createElement('a');link.href=access.signedIn?access.signOutUrl:access.signInUrl;link.target='_top';link.textContent=access.signedIn?'Cerrar sesión':'Iniciar sesión';link.style.cssText='margin-left:auto;color:#82d9fa;text-decoration:underline';banner.append(link);
 if(!access.canWrite){const note=document.createElement('p');note.style.cssText='font-size:13px;color:#efc178';note.textContent='Puedes guardar capturas offline en este dispositivo. Para enviarlas al servidor, inicia sesión con la cuenta autorizada.';document.querySelector('#capture-form').prepend(note);const review=document.querySelector('#review-form');review.querySelectorAll('input,select,textarea,button').forEach(e=>e.disabled=true);const info=document.createElement('p');info.textContent='La revisión documental requiere una sesión autorizada.';review.prepend(info)}
 if(access.canWrite)document.querySelector('#sync-now').click();
}catch{banner.textContent='Sin conexión · las capturas permanecen en el dispositivo. Inicia sesión cuando se restablezca la conexión.'}
