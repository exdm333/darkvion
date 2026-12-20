const mirrorId=new URLSearchParams(location.search).get('mirror');
function appHeaders() {
  const headers={'X-Telegram-Init-Data':tg?.initData||''};
  if (mirrorId) headers['X-Mirror-Id']=mirrorId;
  return headers;
}

function openMirror() {
  const panel=node('div','','mirror-panel');
  const status=node('div',ui.loading);
  status.setAttribute('role','status');
  panel.append(status);
  sheet(ui.mirror,panel);
  let timer;
  async function load(method='GET',body) {
    clearTimeout(timer);
    panel.inert=true;
    try {
      const response=await fetch('/api/me/mirror',{method,headers:{...appHeaders(),'Content-Type':'application/json'},
        body:JSON.stringify(body),cache:'no-store'});
      if (!response.ok) throw Error(response.status);
      const data=await response.json();
      if (!panel.isConnected||!modal.open) return;
      panel.replaceChildren();
      status.textContent='';
      if (!data) {
        const input=node('input');
        input.type='password';
        input.autocomplete='new-password';
        input.placeholder=input.ariaLabel='BotFather · Token';
        const connect=button(ui.mirrorConnect,()=>{
          const token=input.value.trim();
          input.value='';
          load('POST',{token});
        },'bot','buy');
        const link=node('a','@BotFather');
        link.href='https://t.me/BotFather';
        panel.append(node('p',ui.mirrorHelp,'fine'),link,node('div',ui.mirrorPrivacy,'mirror-note'),input,connect,status);
        return;
      }
      const link=node('a','@'+data.username);
      link.href='https://t.me/'+data.username;
      const states={online:ui.mirrorOnline,starting:ui.mirrorStarting,paused:ui.mirrorPaused,
        conflict:ui.mirrorConflict,invalid:ui.mirrorInvalid,retry:ui.mirrorRetry};
      status.textContent=states[data.state];
      const pause=data.enabled&&!['conflict','invalid'].includes(data.state);
      const remove=button(ui.mirrorDelete,()=>{
        clearTimeout(timer);
        panel.replaceChildren(link,node('div',ui.mirrorConfirm,'mirror-note'),status,
          button(ui.mirrorDelete,()=>load('DELETE'),'x','buy'),button(ui.back,()=>load(),'arrow-left'));
      },'x');
      const mainUrl=new URL('/app',location.origin);
      mainUrl.searchParams.set('mirror',data.id);
      panel.append(link,status,button(pause?ui.mirrorPause:ui.mirrorStart,
        ()=>load('PATCH',{enabled:!pause}),'refresh-cw','buy'),
        button('Main Mini App · URL',()=>copy(mainUrl.href),'copy'),remove);
      if (['starting','retry'].includes(data.state)) timer=setTimeout(()=>{
        if (modal.open&&panel.isConnected) load();
      },4000);
    } catch (e) {
      status.textContent=e.message==='401'?ui.retryLogin:ui.mirrorError;
    } finally {panel.inert=false;}
  }
  load();
}
