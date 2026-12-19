const inbox=document.getElementById('inbox');
const inboxFiles=new Set();
let inboxRequest;
const authorPhotos=new Map();
const visibleAuthors=typeof IntersectionObserver==='undefined'?null:new IntersectionObserver(entries=>{
  for (const entry of entries) {
    if (!entry.isIntersecting || !entry.target.isConnected) continue;
    visibleAuthors.unobserve(entry.target);
    loadAuthorPhoto(entry.target);
  }
},{root:inbox,rootMargin:'100px'});

function openInbox(id) {
  const hash='#notifications'+(id?'/'+id:'');
  if (hash!==location.hash) history.pushState({fromSlides:true},'',hash);
  showPage();
}

function clearInbox() {
  inboxRequest?.abort();
  visibleAuthors?.disconnect();
  authorPhotos.clear();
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

async function loadAuthorPhoto(target) {
  const {author,eventId}=target.dataset;
  const {signal}=inboxRequest;
  if (!authorPhotos.has(author)) {
    const photo=eventRequest('/'+eventId+'/avatar',signal).then(async response=>{
      if (response.status!==200) return;
      const blob=await response.blob();
      if (signal.aborted) return;
      const url=URL.createObjectURL(blob);
      inboxFiles.add(url);
      return url;
    }).catch(()=>null);
    authorPhotos.set(author,photo);
  }
  const url=await authorPhotos.get(author);
  if (!url || signal.aborted) return;
  const image=new Image();
  image.alt='';
  image.onload=()=>{if (!signal.aborted) target.replaceChildren(image);};
  image.src=url;
}

function authorPortrait(event,names) {
  const initials=names.map(part=>Array.from(part)[0]).join('').toUpperCase();
  const portrait=node('div',initials,'author-photo');
  if (!initials) portrait.append(icon('user-round'));
  if (event.sender.telegram_id) {
    portrait.dataset.author=event.sender.telegram_id;
    portrait.dataset.eventId=event.id;
    if (visibleAuthors) visibleAuthors.observe(portrait);
    else loadAuthorPhoto(portrait);
  }
  return portrait;
}

function eventHeading(event,detail=false) {
  const titles={deleted:ui.eventDeleted,edited:ui.eventEdited,saved:ui.eventSaved};
  const symbols={deleted:'message-circle',edited:'pencil',saved:'download'};
  const head=node('div','','event-heading');
  const label=node('div','','event-label');
  const sender=event.sender;
  const names=[sender.first_name,sender.last_name].filter(Boolean).map(part=>part.trim()).filter(Boolean);
  const name=names.join(' ') || (sender.username?'@'+sender.username:ui.author);
  const time=new Date(event.updated_at || event.created_at).toLocaleString(en?'en-GB':'ru');
  const count=event.edit_count>1?' · '+ui.editCount+': '+event.edit_count:'';
  const title=node('b',titles[event.kind]+count);
  title.prepend(icon(symbols[event.kind]));
  label.append(title);
  if (!detail) {
    const who=[name,names.length && sender.username?'@'+sender.username:'',sender.telegram_id]
      .filter(Boolean).join(' · ');
    label.append(node('span',who),node('time',time));
    head.append(authorPortrait(event,names),label);
    return head;
  }
  label.append(node('time',time));
  const card=node('div','','author-card');
  const identity=node('div','','author-identity');
  const info=node('div');
  info.append(node('small',ui.author),node('strong',name));
  const badges=[];
  if (typeof sender.is_bot==='boolean') badges.push(sender.is_bot?ui.authorBot:ui.authorUser);
  if (sender.is_premium) badges.push('Telegram Premium');
  if (badges.length) info.append(node('small',badges.join(' · ')));
  identity.append(authorPortrait(event,names),info);
  card.append(identity);
  if (sender.username && /^[A-Za-z0-9_]+$/.test(sender.username)) {
    const profile=node('a','@'+sender.username,'author-field');
    profile.href='https://t.me/'+sender.username;
    profile.ariaLabel=ui.authorProfile+' @'+sender.username;
    profile.append(icon('arrow-up-right'));
    if (tg?.openTelegramLink) profile.onclick=e=>{
      e.preventDefault();
      tg.openTelegramLink(profile.href);
    };
    card.append(profile);
  } else card.append(node('small',ui.noUsername));
  if (sender.telegram_id) {
    const id=String(sender.telegram_id);
    const field=button('',()=>copy(id),null,'author-field');
    field.append(node('small','Telegram ID'),node('span',id),icon('copy'));
    card.append(field);
  }
  head.append(label,card);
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
  if (event.kind==='edited') {
    const latest=index===event.versions.length-1;
    const label=latest?ui.latestEdit:index?ui.revision+' '+index:ui.original;
    card.append(node('b',label));
    if (latest) card.classList.add('latest');
  }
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
    if (event.kind==='saved' || (info.mime.startsWith('image/') && (event.versions.length<=2 || index===event.versions.length-1))) eventFile(load,path,info,signal);
  }
  if (version.edited_at) card.append(node('time',new Date(version.edited_at).toLocaleString(en?'en-GB':'ru')));
  if (version.sent_at && !index) card.append(node('time',ui.sentAt+' · '+new Date(version.sent_at).toLocaleString(en?'en-GB':'ru')));
  return card;
}

function renderInbox() {
  clearInbox();
  inbox.scrollTop=0;
  document.title=ui.notifications+' · Darkvion';
  $('#inboxTitle').textContent=ui.notifications;
  $('#leaveInbox').ariaLabel=ui.back;
  $('#refreshInbox').ariaLabel=ui.refreshInbox;
  $('#refreshInbox').onclick=renderInbox;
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
        root.append(eventHeading(data,true));
        // Show the latest first, retaining the original attachment indices.
        for (let i=data.versions.length-1;i>=0;i--) {
          root.append(eventVersion(data,data.versions[i],i,signal));
        }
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
