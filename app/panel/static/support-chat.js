// The same conversation is mounted in the Mini App and the owner panel.
function supportChat(root,id,admin=false) {
  const words=admin?{
    loading:'Загрузка…',supportOpen:'Открыто',supportClosed:'Закрыто',supportYou:'Вы',
    supportReply:'Написать ответ',supportSendReply:'Отправить',supportReadOnly:'Обращение закрыто. Доступно только чтение.',
    supportSync:'Не удалось обновить чат. Повторяем подключение…',
    supportMissing:'Обращение недоступно.',supportAuth:'Откройте панель заново через Telegram.',
    supportFailed:'Не удалось отправить сообщение. Попробуйте ещё раз.',supportLimit:'Слишком много сообщений. Попробуйте позже.'
  }:ui;
  const url='/api/'+(admin?'admin':'me')+'/support/'+id;
  const controller=new AbortController();
  const {signal}=controller;
  const date=new Intl.DateTimeFormat(admin?'ru':document.documentElement.lang,{dateStyle:'short',timeStyle:'short'});
  const chat=node('div','','ticket-chat');
  const head=node('div','','ticket-head');
  const identity=node('div','','ticket-identity');
  const title=node('b','#'+id);
  const meta=node('small',words.loading);
  identity.append(title,meta);
  const badge=node('span','','ticket-state');
  head.append(identity,badge);
  const log=node('div','','ticket-log');
  log.setAttribute('role','log');
  const status=node('div','','ticket-status');
  status.setAttribute('role','status');
  const composer=node('form','','ticket-composer');
  const field=node('textarea');
  field.rows=1;
  field.maxLength=2000;
  field.placeholder=words.supportReply;
  field.setAttribute('aria-label',words.supportReply);
  const send=node('button');
  send.type='submit';
  send.ariaLabel=words.supportSendReply;
  send.append(icon('send'));
  send.disabled=true;
  composer.hidden=true;
  composer.append(field,send);
  const closed=node('div',words.supportReadOnly,'ticket-closed');
  closed.hidden=true;
  closed.prepend(icon('check'));
  chat.append(head,log,status,composer,closed);
  root.replaceChildren(chat);

  let cursor=0, started=false, finished=false, loading=false, again=false, timer, key;
  let peer=words.supportTitle;
  async function api(path='',method='GET',data) {
    const response=await fetch(url+path,{
      method,signal:AbortSignal.any?AbortSignal.any([signal,AbortSignal.timeout(15000)]):signal,
      headers:{...(admin?headers:appHeaders()),'Content-Type':'application/json'},
      body:data?JSON.stringify(data):undefined
    });
    if (!response.ok) throw Error(String(response.status));
    return response.json();
  }

  function bubble(message) {
    const mine=!!message.from_admin===admin;
    const box=node('div','','ticket-bubble'+(mine?' mine':''));
    const body=node('div',message.body);
    body.dir='auto';
    box.append(body,node('small',(mine?words.supportYou:peer)+' · '+date.format(new Date(message.created_at))));
    log.append(box);
  }

  function describe(ticket) {
    if (admin) {
      peer=ticket.name||'Пользователь';
      title.textContent=peer+' · №'+id;
      const profile=node('button',(ticket.username?'@'+ticket.username+' · ':'')+'ID '+ticket.telegram_id);
      profile.append(icon('arrow-up-right'));
      profile.onclick=()=>navigate('people',ticket.telegram_id);
      identity.append(profile);
      meta.remove();
    } else {
      title.textContent=words.supportTitle+' · №'+id;
      meta.textContent=date.format(new Date(ticket.created_at));
    }
    badge.textContent=words.supportOpen;
    bubble(ticket);
    started=true;
  }

  function finish(time) {
    finished=true;
    clearTimeout(timer);
    badge.textContent=words.supportClosed;
    badge.classList.add('closed');
    composer.hidden=true;
    close.hidden=true;
    chat.querySelector('.ticket-confirm')?.remove();
    closed.hidden=false;
    closed.title=date.format(new Date(time));
    status.textContent='';
  }

  async function read() {
    clearTimeout(timer);
    if (signal.aborted || finished) return;
    if (loading) {again=true;return;}
    loading=true;
    let retry=true;
    try {
      let page;
      do {
        page=await api(started?'?after='+cursor:'');
        if (signal.aborted) return;
        const stick=!started || log.scrollHeight-log.scrollTop-log.clientHeight<60;
        if (!started) describe(page.ticket);
        for (const message of page.messages) {
          bubble(message);
          cursor=message.id;
        }
        if (!page.closed_at) {
          composer.hidden=false;
          close.hidden=!admin;
        } else if (!page.more) finish(page.closed_at);
        if (stick) log.scrollTop=log.scrollHeight;
      } while (page.more);
      if (status.textContent===words.supportSync) status.textContent='';
    } catch (error) {
      if (signal.aborted) return;
      if (['401','403','404'].includes(error.message)) {
        retry=false;
        if (!started) meta.textContent='';
        composer.hidden=close.hidden=true;
        status.textContent=error.message==='404'?words.supportMissing:words.supportAuth;
      } else status.textContent=words.supportSync;
    } finally {
      loading=false;
      if (!signal.aborted && !finished && retry && !document.hidden) {
        timer=setTimeout(read,again?0:3000);
      }
      again=false;
    }
  }

  const close=node('button','Закрыть обращение','ticket-close');
  close.hidden=true;
  if (admin) {
    close.prepend(icon('check'));
    const confirmClose=node('div','','ticket-confirm');
    const cancel=node('button','Отмена');
    const apply=node('button','Закрыть','ticket-close');
    confirmClose.append(node('span','После закрытия чат можно будет только читать.'),cancel,apply);
    confirmClose.hidden=true;
    chat.append(close,confirmClose);
    close.onclick=()=>{confirmClose.hidden=false;};
    cancel.onclick=()=>{confirmClose.hidden=true;};
    apply.onclick=async ()=>{
      confirmClose.hidden=true;
      close.disabled=true;
      try {
        await api('','PATCH',{status:'closed'});
        composer.hidden=close.hidden=true;
        read();
      } catch {
        if (!signal.aborted) status.textContent='Не удалось закрыть обращение. Повторите попытку.';
      } finally {close.disabled=false;}
    };
  }
  field.oninput=()=>{
    key=undefined;
    send.disabled=!field.value.trim();
    field.style.height='auto';
    field.style.height=field.scrollHeight+'px';
  };
  field.onkeydown=event=>{
    if (event.key==='Enter' && !event.shiftKey && !event.isComposing && !matchMedia('(pointer:coarse)').matches) {
      event.preventDefault();
      composer.requestSubmit();
    }
  };
  composer.onsubmit=async event=>{
    event.preventDefault();
    const body=field.value.trim();
    if (!body || send.disabled || finished) return;
    send.disabled=field.readOnly=true;
    close.disabled=true;
    key ??= crypto.randomUUID();
    status.textContent='';
    try {
      await api('','POST',{body,client_id:key});
      field.value='';
      field.oninput();
      log.scrollTop=log.scrollHeight;
      read();
    } catch (error) {
      if (!signal.aborted) {
        if (error.message==='409') read();
        else status.textContent=error.message==='429'?words.supportLimit:words.supportFailed;
      }
    } finally {
      field.readOnly=close.disabled=false;
      send.disabled=!field.value.trim();
    }
  };
  document.addEventListener('visibilitychange',()=>{
    if (document.hidden) clearTimeout(timer);
    else read();
  },{signal});
  read();
  return {
    refresh:read,
    stop() {
      clearTimeout(timer);
      controller.abort();
      root.replaceChildren();
    }
  };
}
