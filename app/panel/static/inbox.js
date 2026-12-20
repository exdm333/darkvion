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
    headers:appHeaders(),signal,cache:'no-store'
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

const eventIcons={
  text:'message-circle',contact:'contact-round',venue:'map-pin',location:'map',
  photo:'image',live_photo:'image',video:'video',video_note:'video',voice:'mic',
  animation:'film',document:'file-text',sticker:'sticker',audio:'music',
  poll:'list-checks',checklist:'list-checks',game:'gamepad-2',dice:'dice-5'
};

function messageKind(kind,compact=false) {
  const block=node('div','',compact?'kind-chip':'kind-block');
  block.append(icon(eventIcons[kind] || 'files'));
  if (!compact) block.append(node('small',ui.messageType));
  block.append(node('strong',ui['kind-'+kind] || ui['kind-unknown']));
  return block;
}

function eventContent(card,kind,info) {
  function tile(title,subtitle) {
    const box=node('div','','attachment-tile');
    const text=node('div');
    if (title) text.append(node('strong',title));
    if (subtitle) text.append(node('small',subtitle));
    box.append(icon(eventIcons[kind] || 'files'),text);
    card.append(box);
  }
  if (kind==='contact') {
    const phone=info.phone_number;
    tile([info.first_name,info.last_name].filter(Boolean).join(' ') || ui['kind-contact'],phone);
    if (phone) card.append(button(ui.copyPhone,()=>copy(phone),'copy'));
  } else if (kind==='location' || kind==='venue') {
    const {latitude:lat,longitude:lon}=info;
    const valid=Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat)<=90 && Math.abs(lon)<=180;
    const coords=valid?lat+', '+lon:'';
    tile(info.title || info.address || coords,[info.title && info.address,(info.title || info.address) && coords].filter(Boolean).join('\n'));
    if (valid) {
      const actions=node('div','','coordinate-actions');
      const map=node('a',ui.openMap,'action');
      map.href='https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(coords);
      map.target='_blank';
      map.rel='noopener noreferrer';
      map.prepend(icon('arrow-up-right'));
      if (tg?.openLink) map.onclick=e=>{e.preventDefault();tg.openLink(map.href);};
      const duplicate=button('',()=>copy(coords),'copy');
      duplicate.ariaLabel=ui.copyCoords;
      actions.append(map,duplicate);
      card.append(actions);
    }
  } else if (kind==='poll') {
    const poll=node('div','','event-poll');
    poll.append(node('strong',info.question));
    for (const [i,option] of (info.options || []).entries()) {
      const line=node('div');
      line.append(node('small',i+1),node('span',option));
      poll.append(line);
    }
    const meta=[info.total_voter_count!=null && ui.pollVotes+' · '+info.total_voter_count,
      info.is_closed && ui.pollClosed].filter(Boolean);
    if (meta.length) poll.append(node('small',meta.join(' · ')));
    card.append(poll);
  } else if (kind==='dice') {
    tile(info.emoji,info.value);
  } else if (kind==='sticker' && (info.emoji || info.set_name)) {
    tile(info.set_name,info.emoji);
  } else {
    const meta=[info.performer,info.title && info.file_name];
    if (info.duration!=null) meta.push(Math.floor(info.duration/60)+':'+String(info.duration%60).padStart(2,'0'));
    if (info.file_size) meta.push(new Intl.NumberFormat(en?'en':'ru',{
      style:'unit',unit:info.file_size>=1048576?'megabyte':'kilobyte',maximumFractionDigits:1
    }).format(info.file_size/(info.file_size>=1048576?1048576:1024)));
    const extra=meta.filter(Boolean).join(' · ');
    if (info.title || info.file_name || extra) tile(info.title || info.file_name || ui['kind-'+kind],extra);
    if (info.details) card.append(node('p',info.details,'event-details'));
  }
}

function eventDate(event) {
  return new Date(event.updated_at || event.created_at);
}

function eventHeading(event,detail=false) {
  const titles={deleted:ui.eventDeleted,edited:ui.eventEdited,saved:ui.eventSaved};
  const symbols={deleted:'message-circle',edited:'pencil',saved:'download'};
  const head=node('div','','event-heading');
  head.dataset.kind=event.kind;
  const label=node('div','','event-label');
  const sender=event.sender;
  const names=[sender.first_name,sender.last_name].filter(Boolean).map(part=>part.trim()).filter(Boolean);
  const name=names.join(' ') || (sender.username?'@'+sender.username:ui.author);
  const time=eventDate(event);
  const stamp=node('time',detail?time.toLocaleString(en?'en-GB':'ru'):
    time.toLocaleTimeString(en?'en-GB':'ru',{hour:'2-digit',minute:'2-digit'}));
  stamp.dateTime=event.updated_at||event.created_at;
  stamp.title=time.toLocaleString(en?'en-GB':'ru');
  const count=event.edit_count>1?' · '+ui.editCount+': '+event.edit_count:'';
  const title=node('b',titles[event.kind]+(detail?count:''));
  if (!detail) {
    const portrait=node('div','','event-portrait');
    portrait.append(authorPortrait(event,names),icon(symbols[event.kind]));
    const header=node('div','','event-sender');
    const who=node('strong',name);
    who.title=[name,sender.username?'@'+sender.username:'',sender.telegram_id].filter(Boolean).join(' · ');
    header.append(who,stamp);
    const meta=node('div','','event-meta');
    meta.append(messageKind(event.message_type,true));
    if (count) meta.append(node('small',ui.editCount+' · '+event.edit_count));
    label.append(header,title,meta);
    head.append(portrait,label);
    return head;
  }
  title.prepend(icon(symbols[event.kind]));
  label.append(title,stamp);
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

async function eventFile(target,preview,path,info,signal) {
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
      preview.replaceWith(media);
    }
    preview.remove();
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
    const tag=node('b',label,'revision-tag');
    tag.prepend(icon(latest?'check':'clock-3'));
    card.append(tag);
    if (latest) card.classList.add('latest');
  }
  const {info,type,text}=version;
  card.append(messageKind(type));
  eventContent(card,type,info);
  // Reserve the preview above the caption even when the file is opened later.
  const preview=node('div');
  preview.hidden=true;
  const caption=text?node('p',text,'event-caption'):null;
  if (info.mime) {
    const path='/'+event.id+'/file/'+index;
    const load=button(ui.loadFile,()=>eventFile(load,preview,path,info,signal),'download');
    card.append(preview);
    if (caption) card.append(caption);
    card.append(load);
    const auto=event.kind==='saved' || (info.mime.startsWith('image/') &&
      (event.versions.length<=2 || index===event.versions.length-1));
    if (auto) load.click();
  } else {
    if (caption) card.append(caption);
    else if (type==='text') card.append(node('p',ui.emptyMessage));
    if (['photo','live_photo','video','video_note','audio','voice','document','animation','sticker'].includes(type)) {
      card.append(node('small',ui.noAttachment));
    }
  }
  if (caption) {
    const duplicate=button('',()=>copy(text),'copy','copy-caption');
    duplicate.ariaLabel=duplicate.title=ui.guideCopy;
    caption.prepend(duplicate);
  }
  if (version.edited_at) card.append(node('time',new Date(version.edited_at).toLocaleString(en?'en-GB':'ru')));
  if (version.sent_at && !index) card.append(node('time',ui.sentAt+' · '+new Date(version.sent_at).toLocaleString(en?'en-GB':'ru')));
  return card;
}

function inboxState(title,description='',loading=false) {
  const box=node('div','','inbox-state'+(loading?' waiting':''));
  const mark=node('div','','state-mark');
  mark.append(icon(loading?'refresh-cw':'bell-ring'));
  box.append(mark,node('strong',title));
  if (description) box.append(node('p',description));
  return box;
}

function renderInbox() {
  clearInbox();
  const root=$('#events');
  root.scrollTop=0;
  document.title=ui.notifications+' · Darkvion';
  $('#inboxTitle').textContent=ui.notifications;
  $('#leaveInbox').ariaLabel=ui.back;
  $('#refreshInbox').ariaLabel=ui.refreshInbox;
  $('#refreshInbox').onclick=renderInbox;
  if (!me) {
    root.append(inboxState(pending?ui.loading:problem(errorStatus),'',pending));
    return;
  }
  inboxRequest=new AbortController();
  const {signal}=inboxRequest;
  const id=location.hash.split('/')[1];
  let day;
  async function load(before) {
    const status=before?node('p',ui.loading):inboxState(ui.loading,'',true);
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
      if (!data.items.length && !before) root.append(inboxState(ui.inboxQuiet,ui.emptyInbox));
      for (const [index,event] of data.items.entries()) {
        const date=eventDate(event);
        const dateText=date.toLocaleDateString(en?'en-GB':'ru',{day:'numeric',month:'long',year:'numeric'});
        if (dateText!==day) {
          day=dateText;
          const heading=node('h3',day,'events-date');
          heading.prepend(icon('calendar-days'));
          root.append(heading);
        }
        const row=button('',()=>openInbox(event.id),null,'event-row');
        row.style.setProperty('--delay',Math.min(index,6)*28+'ms');
        row.append(eventHeading(event),icon('chevron-right'));
        root.append(row);
      }
      if (data.more) {
        const more=button(ui.earlier,()=>{more.remove();load(data.items[data.items.length-1].id);});
        root.append(more);
      }
    } catch (error) {
      if (signal.aborted) return;
      const message=error.message==='404'?ui.eventMissing:problem(error.message);
      if (before) {
        const retry=button(ui.earlier,()=>{retry.remove();load(before);},'refresh-cw');
        status.replaceWith(retry);
        toast(message);
      }
      else root.replaceChildren(inboxState(message));
    }
  }
  load();
}
