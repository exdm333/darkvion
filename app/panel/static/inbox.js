const inbox=document.getElementById('inbox');
const inboxFiles=new Set();
let inboxRequest;

function openInbox(id) {
  const hash='#notifications'+(id?'/'+id:'');
  if (hash!==location.hash) history.pushState({fromSlides:true},'',hash);
  showPage();
}

function clearInbox() {
  inboxRequest?.abort();
  for (const url of inboxFiles) URL.revokeObjectURL(url);
  inboxFiles.clear();
  $('#events').replaceChildren();
}

async function eventRequest(path,signal) {
  const response=await fetch('/api/me/notifications'+path,{
    headers:{'X-Telegram-Init-Data':tg.initData},signal,cache:'no-store'
  });
  if (!response.ok) throw new Error(String(response.status));
  return response;
}

function eventHeading(event) {
  const titles={deleted:ui.eventDeleted,edited:ui.eventEdited,saved:ui.eventSaved};
  const symbols={deleted:'message-circle',edited:'pencil',saved:'download'};
  const head=node('div','','event-heading');
  const label=node('div');
  const sender=event.sender;
  const name=[sender.first_name,sender.last_name].filter(Boolean).join(' ');
  const who=[name,sender.username?'@'+sender.username:'',sender.telegram_id].filter(Boolean).join(' · ');
  const time=new Date(event.created_at).toLocaleString(en?'en-GB':'ru');
  label.append(node('b',titles[event.kind]),node('span',who),node('time',time));
  head.append(icon(symbols[event.kind]),label);
  return head;
}

async function eventFile(target,path,info,signal) {
  target.disabled=true;
  target.textContent=ui.loading;
  try {
    const response=await eventRequest(path,signal);
    const blob=await response.blob();
    if (signal.aborted) return;
    const url=URL.createObjectURL(blob);
    inboxFiles.add(url);
    const type=blob.type.split('/')[0];
    const file=node('a',ui.saveFile,'action');
    file.href=url;
    file.download=info.file_name || 'Darkvion.'+blob.type.split('/')[1];
    file.prepend(icon('download'));
    if (['image','video','audio'].includes(type)) {
      const media=node(type==='image'?'img':type);
      media.controls=true;
      media.playsInline=true;
      media.alt=info.file_name || '';
      media.src=url;
      target.before(media);
    }
    target.replaceWith(file);
  } catch {
    if (signal.aborted) return;
    target.disabled=false;
    target.textContent=ui.loadFile;
    toast(ui.fileError);
  }
}

function eventVersion(event,version,index,signal) {
  const card=node('div','','event-version');
  if (event.kind==='edited') card.append(node('b',index?ui.afterEdit:ui.beforeEdit));
  const info=version.info;
  const coordinates=info.latitude!=null?[info.latitude,info.longitude].join(', '):'';
  const details=[version.text,info.title,info.performer,info.file_name,info.question,
    ...(info.options || []),info.address,coordinates,info.first_name,info.last_name,
    info.phone_number,info.details,info.emoji,info.value].filter(value=>value!=null && value!=='');
  if (details.length) card.append(node('p',details.join('\n')));
  else if (!info.mime) card.append(node('p',version.type==='text'?ui.emptyMessage:version.type));
  if (info.mime) {
    const path='/'+event.id+'/file/'+index;
    const load=button(ui.loadFile,()=>eventFile(load,path,info,signal),'download');
    card.append(load);
    if (event.kind==='saved' || info.mime.startsWith('image/')) eventFile(load,path,info,signal);
  }
  if (version.sent_at) card.append(node('time',new Date(version.sent_at).toLocaleString(en?'en-GB':'ru')));
  return card;
}

function renderInbox() {
  clearInbox();
  inbox.scrollTop=0;
  document.title=ui.notifications+' · Darkvion';
  $('#inboxTitle').textContent=ui.notifications;
  $('#leaveInbox').ariaLabel=ui.back;
  const root=$('#events');
  if (!me) {
    root.append(node('p',pending?ui.loading:problem(errorStatus)));
    return;
  }
  inboxRequest=new AbortController();
  const {signal}=inboxRequest;
  const id=location.hash.split('/')[1];
  async function load(before) {
    const status=node('p',ui.loading);
    root.append(status);
    try {
      const path=id?'/'+id:before?'?before='+before:'';
      const data=await (await eventRequest(path,signal)).json();
      if (signal.aborted) return;
      status.remove();
      if (id) {
        root.append(eventHeading(data));
        data.versions.forEach((v,i)=>root.append(eventVersion(data,v,i,signal)));
        return;
      }
      if (!data.items.length && !before) root.append(node('p',ui.emptyInbox));
      for (const event of data.items) {
        const row=button('',()=>openInbox(event.id),null,'event-row');
        row.append(eventHeading(event),icon('chevron-right'));
        root.append(row);
      }
      if (data.more) {
        const more=button(ui.earlier,()=>{more.remove();load(data.items[data.items.length-1].id);});
        root.append(more);
      }
    } catch (error) {
      if (!signal.aborted) status.textContent=error.message==='404'?ui.eventMissing:problem(error.message);
    }
  }
  load();
}
