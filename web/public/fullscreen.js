const button=document.getElementById('app-fullscreen');
function updateFullscreen(){
 const active=document.fullscreenElement===document.documentElement;
 button.setAttribute('aria-pressed',String(active));
 button.setAttribute('aria-label',active?'Salir de pantalla completa del aplicativo':'Pantalla completa del aplicativo');
 button.querySelector('span').textContent=active?'Salir de pantalla completa':'Pantalla completa';
 button.title=active?'Salir de pantalla completa (Esc)':'Ampliar todo el aplicativo';
}
button.addEventListener('click',async()=>{
 try{
  if(document.fullscreenElement)await document.exitFullscreen();
  else await document.documentElement.requestFullscreen();
 }catch{
  const notice=document.getElementById('toast');
  notice.textContent='El navegador no permite pantalla completa. Usa F11 o la opción de pantalla completa del navegador.';
  notice.hidden=false;setTimeout(()=>notice.hidden=true,7000);
 }
});
document.addEventListener('fullscreenchange',updateFullscreen);
updateFullscreen();
