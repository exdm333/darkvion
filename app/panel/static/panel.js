const $ = selector => document.querySelector(selector);
const tg = window.Telegram?.WebApp;
const list = $('#list'), search = $('#filters input'), dialog = $('dialog');
const statusText = $('#feedback'), refresh = $('#refresh'), more = $('#more');
const roles = { user: 'Пользователь', owner: 'Владелец', admin: 'Администратор' };
const dates = new Intl.DateTimeFormat('ru', { dateStyle: 'short', timeStyle: 'short' });
tg?.ready();
tg?.expand();
if (tg?.isVersionAtLeast?.('6.9')) tg.setHeaderColor?.('#0e0e12');
if (tg?.isVersionAtLeast?.('6.1')) tg.setBackgroundColor?.('#0e0e12');
if (tg?.isVersionAtLeast?.('7.10')) tg.setBottomBarColor?.('#0e0e12');


function node(tag, text = '', cls = '') {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = cls;
  return el;
}

function icon(id, cls = '') {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const use = document.createElementNS(svg.namespaceURI, 'use');
  use.setAttribute('href', '/static/icons.svg#' + id);
  svg.setAttribute('class', cls);
  svg.append(use);
  return svg;
}

const photos = new IntersectionObserver(entries => {
  for (const {target, isIntersecting} of entries) {
    if (!isIntersecting) continue;
    photos.unobserve(target);
    loadPhoto(target);
  }
}, {rootMargin:'80px'});

async function loadPhoto(target) {
  try {
    const response = await fetch('/api/users/'+target.dataset.uid+'/avatar',{headers});
    if (response.status !== 200 || !target.isConnected) return;
    const url = URL.createObjectURL(await response.blob());
    try {
      const image = new Image();
      image.alt = '';
      image.src = url;
      await image.decode();
      if (target.isConnected) target.replaceChildren(image);
    } finally { URL.revokeObjectURL(url); }
  } catch {
    // The initials remain visible if Telegram or the network is unavailable.
  }
}

function avatar(user) {
  const initials = [user.first_name, user.last_name].map(s => Array.from(s || '')[0]).join('');
  const el = node('span', initials.toUpperCase(), 'avatar');
  if (!initials) el.append(icon('users'));
  el.dataset.uid = user.telegram_id;
  photos.observe(el);
  el.style.setProperty('--h', [358,15,330,32,340][user.telegram_id % 5]);
  return el;
}

let chatRequest;
let chatBack;

function details(user, name) {
  const article = $('article');
  const title = node('h2', name);
  title.id = 'name';
  const tabs = node('div','','tabs');
  const profile = node('section','','profile-data');
  const editor = node('section','','editor');
  const chats = node('section','','chats');
  article.replaceChildren(avatar(user), title, node('em', user.username ? '@'+user.username : 'Без username'),
    tabs,profile,editor,chats);

  profileCards(profile,user);
  controls(editor,user,profile);
  const sections = [['user-round','Профиль',profile],['pencil','Правка',editor],['messages-square','Диалоги',chats]];
  for (const [symbol,label,panel] of sections) {
    if (panel===editor && (user.owner || user.role==='owner')) {
      panel.hidden = true;
      continue;
    }
    const button = node('button');
    button.append(icon(symbol),label);
    tabs.append(button);
    button.onclick = () => {
      chatRequest?.abort();
      chatBack = null;
      chats.replaceChildren();
      for (const el of tabs.children) el.setAttribute('aria-pressed',el===button);
      for (const [, ,section] of sections) section.hidden = section!==panel;
      if (panel===chats) conversation(chats,user);
      dialog.scrollTop = 0;
    };
  }
  tabs.firstChild.click();
  dialog.showModal();
  dialog.scrollTop = 0;
  tg?.BackButton?.show();
}

const sheet = $('#message-actions');
const extensions = {'image/jpeg':'jpg','image/gif':'gif','image/webp':'webp','video/mp4':'mp4',
  'video/webm':'webm','audio/mpeg':'mp3','audio/ogg':'ogg','audio/mp4':'m4a','audio/wav':'wav',
  'application/x-tgsticker':'tgs'};
const chatClock = new Intl.DateTimeFormat('ru', {hour:'2-digit',minute:'2-digit'});
function dayLabel(date) {
  const now = new Date();
  const yesterday = new Date();
  yesterday.setDate(now.getDate()-1);
  if (date.toDateString()===now.toDateString()) return 'Сегодня';
  if (date.toDateString()===yesterday.toDateString()) return 'Вчера';
  return date.toLocaleDateString('ru',{day:'numeric',month:'long',
    year:date.getFullYear()===now.getFullYear()?undefined:'numeric'});
}

// Telegram offsets and JS string slices both use UTF-16 code units.
function formattedText(text, entities=[]) {
  const root = node('div','','message-text');
  root.dir='auto';
  const tags = new Map(Object.entries({bold:'strong',italic:'i',underline:'u',strikethrough:'s',
    code:'code',pre:'pre',blockquote:'blockquote',expandable_blockquote:'blockquote',spoiler:'button'}));
  const stack = [{el:root,end:text.length}];
  let cursor=0;
  function advance(end) {
    const parent=stack.at(-1);
    parent.el.append(text.slice(cursor,end));
    cursor=end;
  }
  for (const {type,offset,length} of [...entities].sort((a,b)=>a.offset-b.offset || b.length-a.length)) {
    if (!tags.has(type) || offset<cursor || length<=0) continue;
    while (stack.length>1 && offset>=stack.at(-1).end) {
      advance(stack.at(-1).end);
      stack.pop();
    }
    if (offset+length>stack.at(-1).end) continue;
    advance(offset);
    const el=node(tags.get(type));
    if (type==='spoiler') {
      el.className='spoiler';
      el.setAttribute('aria-label','Показать скрытый текст');
      el.onclick=()=>el.replaceWith(...el.childNodes);
    }
    stack.at(-1).el.append(el);
    stack.push({el,end:offset+length});
  }
  while (stack.length) {
    advance(stack.at(-1).end);
    stack.pop();
  }
  return root;
}

function fileSummary(m) {
  const seconds=m.duration;
  const size=m.file_size;
  return [seconds!=null && Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0'),
    size && (size<1048576 ? Math.ceil(size/1024)+' КБ' : (size/1048576).toFixed(1)+' МБ')
  ].filter(Boolean).join(' · ');
}

function messageBubble(item, path, signal, previews) {
  const m = item.meta;
  const el = node('div','',item.outgoing?'bubble sent':'bubble received');
  const message = [];
  const file = '/api/'+path+'/'+item.id+'/file';
  const picture = m.mime?.startsWith('image/');
  const playable = /^(audio|video)\//.test(m.mime);
  const filename = m.file_name || item.type+'-'+item.number+'.'+(extensions[m.mime] || 'bin');
  const coords = m.latitude!=null && m.longitude!=null ? m.latitude+', '+m.longitude : '';
  const content = value => {
    if (value==null || value==='') return;
    message.push(String(value));
    el.append(node('div',value));
  };
  if (m.reply_to) {
    const quote=node('div','Ответ на сообщение №'+m.reply_to,'quote');
    quote.dataset.reply=m.reply_to;
    el.append(quote);
  }
  if (picture) {
    const img = node('img');
    img.alt = item.label;
    img.draggable = false;
    img.dataset.url = file+(m.preview?'?preview=1':'');
    if (item.type==='sticker') el.classList.add('sticker');
    el.append(img);
    previews.observe(img);
  } else if (m.mime || m.phone_number) {
    const card=node('div','','attachment');
    const badge=node('span');
    badge.append(icon(m.phone_number?'user-round':playable?'play':'files'));
    const info=node('div');
    const title=m.phone_number ? [m.first_name,m.last_name].filter(Boolean).join(' ') :
      m.title || m.file_name || item.label;
    const subtitle=m.phone_number || [m.performer,fileSummary(m)].filter(Boolean).join(' · ');
    info.append(node('strong',title || item.label),node('small',subtitle));
    card.append(badge,info);
    el.append(card);
    message.push(title,subtitle);
    if (playable) {
      const play=node('button','','attachment-play');
      play.setAttribute('aria-label','Воспроизвести');
      badge.replaceWith(play);
      play.append(icon('play'));
      play.onclick=async ()=>{
        if (sheet.open) return;
        play.disabled=true;
        const media=node(m.mime.split('/')[0],'',item.type==='video_note'?'round':'');
        const fail=()=>{
          info.querySelector('small').textContent='Просмотр недоступен';
          media.remove();
          play.disabled=false;
          play.hidden=false;
        };
        try {
          const data=await fetchMedia(file,signal);
          if (signal.aborted) return;
          const url=URL.createObjectURL(data);
          signal.addEventListener('abort',()=>{ media.pause(); URL.revokeObjectURL(url); },{once:true});
          media.controls=true;
          media.playsInline=true;
          media.onerror=fail;
          media.src=url;
          card.after(media);
          play.hidden=true;
          media.play().catch(()=>{});
        } catch { fail(); }
      };
    }
  } else if (m.question) {
    el.append(node('strong',m.question),node('small',m.is_closed?'Опрос завершён':'Опрос'));
    message.push(m.question);
    for (const option of m.options || []) {
      el.append(node('div',option,'poll-option'));
      message.push(option);
    }
    content('Голосов: '+m.total_voter_count);
  } else if (item.type!=='text') {
    el.append(node('strong',item.label));
    for (const value of [m.title,m.performer,m.file_name]) content(value);
  }
  for (const value of [m.address,coords,m.details]) content(value);
  if (m.emoji && item.type!=='sticker') content([m.emoji,m.value,m.set_name].filter(v=>v!=null).join(' · '));
  if (item.text) {
    message.push(item.text);
    el.append(formattedText(item.text,m.formatting));
  }
  const bottom = node('div','','bubble-foot');
  const more = node('button');
  more.setAttribute('aria-label','Действия с сообщением');
  more.append(icon('ellipsis'));
  bottom.append(node('time',chatClock.format(new Date(item.date))),more);
  el.append(bottom);

  function open() {
    if (sheet.open || signal.aborted) return;
    const title = node('h3',item.label);
    const feedback = node('p');
    feedback.setAttribute('role','status');
    const actions = node('div','','message-options');
    sheet.replaceChildren(title,actions,feedback);
    const session = new AbortController();
    const urls = [];
    sheet.onclose = () => {
      session.abort();
      urls.forEach(url=>URL.revokeObjectURL(url));
      sheet.replaceChildren();
    };
    function action(symbol,label,handler) {
      const button = node('button');
      button.append(icon(symbol),label);
      button.onclick = async () => {
        feedback.textContent = '';
        button.disabled = true;
        try { await handler(); }
        catch (e) { feedback.textContent = e.message || 'Действие недоступно'; }
        finally { button.disabled=false; }
      };
      actions.append(button);
    }
    function copy(label,value) {
      action('copy',label,async ()=>{
        try { await navigator.clipboard.writeText(value); feedback.textContent='Скопировано'; }
        catch { feedback.textContent='Скопируйте вручную:\n'+value; }
      });
    }
    let pending;
    const blob = () => pending ||= fetchMedia(file,session.signal).catch(error=>{
      pending=null;
      throw error;
    });
    if (item.text) copy(item.type==='text'?'Скопировать текст':'Скопировать подпись',item.text);
    if (m.phone_number) copy('Скопировать номер',m.phone_number);
    if (coords) copy('Скопировать координаты',coords);
    if (m.file_name) copy('Скопировать имя файла',m.file_name);
    if (message.length && item.type!=='text' && message.join('\n')!==item.text) {
      copy(item.type==='poll'?'Скопировать опрос':'Скопировать данные',message.join('\n'));
    }
    if (picture || playable) action(picture?'expand':'play',picture?'Открыть фото':'Воспроизвести',async ()=>{
      feedback.textContent='Загрузка…';
      const data = await blob();
      if (session.signal.aborted) return;
      feedback.textContent='';
      const media = node(picture?'img':m.mime.split('/')[0]);
      const url = URL.createObjectURL(data);
      urls.push(url);
      media.controls=true;
      media.playsInline=true;
      media.src=url;
      media.onerror=()=>{ feedback.textContent='Просмотр недоступен. Скачайте файл.'; };
      sheet.querySelector('.viewer')?.remove();
      media.className='viewer';
      title.after(media);
      if (playable) media.play().catch(()=>{});
    });
    if (m.mime) action('download','Скачать',async ()=>{
      feedback.textContent='Загрузка…';
      const data = await blob();
      if (session.signal.aborted) return;
      const link = node('a');
      link.href=URL.createObjectURL(data);
      link.download=filename;
      link.click();
      setTimeout(()=>URL.revokeObjectURL(link.href),60000);
      feedback.textContent='';
    });
    action('info','Информация',()=>{
      feedback.textContent = item.label+' · №'+item.number+'\n'+dates.format(new Date(item.date))+
        (item.outgoing?' · Исходящее':' · Входящее');
    });
    action('x','Закрыть',()=>sheet.close());
    sheet.showModal();
  }
  let timer, start;
  function cancel() { clearTimeout(timer); }
  el.onpointerdown = event => {
    if (!event.isPrimary || event.button!==0 || event.target.closest('audio,video')) return;
    start = [event.clientX,event.clientY];
    cancel();
    timer = setTimeout(open,480);
  };
  el.onpointermove = event => {
    if (start && Math.hypot(event.clientX-start[0],event.clientY-start[1])>9) cancel();
  };
  el.onpointerleave = el.onpointercancel = el.onpointerup = cancel;
  el.oncontextmenu = event => { event.preventDefault(); cancel(); open(); };
  more.onclick = open;
  return el;
}

async function fetchMedia(url,signal) {
  const response = await fetch(url,{headers,signal});
  if (response.status===401) throw Error('Откройте панель заново через /admin.');
  if (response.status===413) throw Error('Файл превышает лимит Telegram Bot API.');
  if (!response.ok) throw Error('Файл недоступен в Telegram.');
  return response.blob();
}

function previewObserver(feed,signal) {
  const observer = new IntersectionObserver(entries=>{
    for (const {target,isIntersecting} of entries) {
      if (!isIntersecting) continue;
      observer.unobserve(target);
      fetchMedia(target.dataset.url,signal).then(data=>{
        if (signal.aborted) return;
        const url = URL.createObjectURL(data);
        target.onload = target.onerror = () => URL.revokeObjectURL(url);
        target.src=url;
      }).catch(()=>{target.alt='Превью недоступно';});
    }
  },{root:feed});
  signal.addEventListener('abort',()=>observer.disconnect(),{once:true});
  return observer;
}

function conversation(root,user,peer=null) {
  chatRequest?.abort();
  chatRequest = new AbortController();
  const {signal} = chatRequest;
  const path = 'users/'+user.telegram_id+'/chats'+(peer ? '/'+encodeURIComponent(peer.peer) : '');
  const feed = node('div','',peer?'thread':'contacts');
  const button = node('button','','history');
  const notice = node('p');
  let before;
  root.replaceChildren();
  chatBack = null;
  if (peer) {
    const back = node('button','','peer');
    back.append(icon('arrow-left'),node('b',peer.name || peer.username || peer.peer));
    back.onclick = chatBack = () => conversation(root,user);
    root.append(back);
    feed.append(button);
  }
  root.append(feed);
  if (!peer) root.append(button);
  root.append(notice);

  function contact(item) {
    const link = node('button','','contact');
    const info = node('span','','info');
    info.append(node('b',item.name || item.username || item.peer),
      node('em',(item.username ? '@'+item.username+' · ' : '')+dates.format(new Date(item.date))));
    link.append(icon('user-round'),info,fmt(item.count),icon('chevron-right'));
    link.onclick = () => conversation(root,user,item);
    return link;
  }

  const previews = previewObserver(feed,signal);
  const messages = new Map();
  function prepend(items) {
    const fragment = document.createDocumentFragment();
    let lastDay;
    for (const item of items) {
      const day=dayLabel(new Date(item.date));
      if (day!==lastDay) fragment.append(node('div',day,'day'));
      lastDay=day;
      messages.set(String(item.number),item);
      fragment.append(messageBubble(item,path,signal,previews));
    }
    const first=button.nextElementSibling;
    if (first?.matches('.day') && first.textContent===lastDay) first.remove();
    button.after(fragment);
    for (const quote of feed.querySelectorAll('[data-reply]')) {
      const original=messages.get(quote.dataset.reply);
      if (!original) continue;
      const sender=original.outgoing ? user.first_name : peer.name || peer.username;
      quote.replaceChildren(node('strong',sender || 'Ответ'),
        node('span',original.meta.formatting?.some(e=>e.type==='spoiler') ? 'Скрытый текст' :
          original.text || original.meta.title || original.label));
      delete quote.dataset.reply;
    }
  }

  async function page() {
    button.disabled = true;
    button.textContent = 'Загрузка…';
    notice.textContent = '';
    try {
      const data = await request(path+(before?'?before='+before:''),{signal});
      if (signal.aborted) return;
      const anchor = feed.querySelector('.bubble');
      const previous = anchor?.offsetTop;
      if (peer) prepend(data.items.reverse());
      else feed.append(...data.items.map(contact));
      button.hidden = !data.more;
      button.textContent = peer?'Ранее':'Ещё диалоги';
      if (peer) {
        if (anchor) feed.scrollTop += anchor.offsetTop-previous;
        else feed.scrollTop = feed.scrollHeight;
      }
      before = peer ? data.items[0]?.id : data.items.at(-1)?.id;
      if (!data.items.length) notice.textContent = 'Нет сохранённых сообщений.';
    } catch (error) {
      if (signal.aborted) return;
      notice.textContent = error.message;
      button.textContent = 'Повторить';
    } finally { button.disabled=false; }
  }
  button.onclick = page;
  page();
}
function row(user, index) {
  const name = [user.first_name, user.last_name].filter(Boolean).join(' ') || 'Без имени';
  const button = node('button', '', 'row');
  button.style.animationDelay = Math.min(index, 8)*32 + 'ms';
  const info = node('span', '', 'info');
  info.append(node('b', name), node('em', (user.username ? '@'+user.username+' · ' : '')+'ID '+user.telegram_id));
  button.append(avatar(user), info);
  const created=new Date(user.created_at);
  const stamp=Number.isFinite(created.getTime()) ? dates.format(created) : '—';
  const role=user.owner?'owner':user.role;
  const badge=node('span',roles[role]||roles.user,'role-label');
  const status=node('span',user.is_blocked?'Ограничен':'Разрешён','access-label');
  if (user.is_blocked) status.classList.add('limited');
  if (role!=='user') badge.prepend(icon('shield-check'));
  button.append(node('span',stamp,'created'),badge,status);
  button.append(icon('chevron-right'));
  button.onclick = () => details(user, name);
  return button;
}

const headers = {'X-Telegram-Init-Data': tg?.initData || ''};
const labels = Object.fromEntries([...document.querySelectorAll('nav button')].map(b=>[b.dataset.tab,b.textContent]));
const fmt = n => n.toLocaleString('ru');
let tab = new URLSearchParams(location.search).get('view')==='support'?'support':'home', controller, timer;

async function request(path, options) {
  const res = await fetch('/api/' + path, {headers, ...options});
  if (res.status === 401) throw Error('Откройте панель заново через /admin в Telegram.');
  if (res.status === 403) throw Error('Доступ запрещён.');
  if (!res.ok) throw Error('Ошибка сервера. Обновите данные.');
  if (res.status !== 204) return res.json();
}

function controls(article, user, profile) {
  const changes = {};
  const actions = node('div', '', 'actions');
  const copy = node('button','Скопировать ID');
  copy.prepend(icon('copy'));
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(String(user.telegram_id));
      copy.textContent = 'Скопировано';
    } catch { copy.textContent = user.telegram_id; }
  };
  profile.prepend(copy);
  const editable = !user.owner && user.role !== 'owner';
  const save = node('button','Сохранить','primary');
  save.disabled = true;
  const notice = node('p');
  if (!editable) return;
  let confirming = false;
  function change(key,next) {
    confirming = false;
    notice.textContent = '';
    save.textContent = 'Сохранить';
    if (next === user[key]) delete changes[key];
    else changes[key] = next;
    save.disabled = !Object.keys(changes).length;
  }
  const names = node('div','','group');
  names.append(node('h3','Данные в Darkvion'));
  for (const [label,key] of [['Имя','first_name'],['Фамилия','last_name'],['Username','username']]) {
    const field = node('label',label);
    const input = node('input');
    input.type='text';
    input.name=key;
    input.value=user[key] || '';
    input.maxLength=key==='username'?64:128;
    input.oninput=()=>change(key,input.value.trim() || null);
    field.append(input);
    names.append(field);
  }
  const access = node('div','','group');
  access.append(node('h3','Доступ и уведомления'));
  article.append(names,access);
  for (const [label, key, values] of [
    ['Роль в базе','role',{user:'Пользователь',admin:'Администратор'}],
    ['Язык бота','language_code',{ru:'Русский',en:'English'}],
    ['Уведомлять об изменениях','notify_on_edit'],
    ['Уведомлять об удалении','notify_on_delete'],
    ['Блокировать команды и кнопки','is_blocked']
  ]) {
    const field = node('footer',label);
    const value = user[key];
    const control = node('span');
    if (values) {
      control.id = 'edit-'+key;
      const options = new Map(Object.entries(values));
      if (!options.has(value)) options.set(value,value);
      picker(control,label,next=>change(key,next),options).select(value);
    } else {
      const input = node('input');
      input.type = 'checkbox';
      input.checked = value;
      input.setAttribute('aria-label',label);
      input.onchange = () => change(key,input.checked);
      control.append(input);
    }
    field.append(control);
    access.append(field);
  }
  actions.append(save);
  save.onclick = async () => {
    if (!confirming) {
      confirming = true;
      save.textContent = 'Подтвердить';
      notice.textContent = 'Применить изменения для ID '+user.telegram_id+'?';
      return;
    }
    article.querySelectorAll('input,.picker button').forEach(el => el.disabled = true);
    save.disabled = true;
    try {
      await request('users/'+user.telegram_id, {
        method:'PATCH', headers:{...headers,'Content-Type':'application/json'},
        body: JSON.stringify(changes)
      });
      if (save.isConnected) dialog.close();
      load();
    } catch (e) {
      if (!article.contains(save)) return;
      article.querySelectorAll('input,.picker button').forEach(el => el.disabled = false);
      notice.textContent = e.message;
      save.disabled = false;
    }
  };
  article.append(actions,notice);
  dialog.scrollTop = 0;
}

function navigate(next, query='', filter='') {
  if (mobile.matches) setMenu(false);
  tab = next;
  openPicker?.close();
  search.value = query;
  filterPicker.select(filter);
  window.scrollTo(0,0);
  load();
}

function dateAt(data,i) {
  if (data.minutes) {
    const instant = new Date(Date.parse(data.start)+i*data.minutes*60000);
    return instant.toISOString().slice(0,16).replace('T',' ');
  }
  const d = new Date(data.start+'T00:00:00Z');
  d.setUTCDate(d.getUTCDate()+i);
  return d.toISOString().slice(0,10);
}

function plot(graph,data,series) {
  const card=graph.closest('.chart');
  card.querySelector('.sum').textContent=fmt(totalOf(series));
  const fade='fade-'+graph.id;
  const ceiling = Math.ceil(Math.max(1,...series)/4)*4;
  const points = series.map((n,i)=>[1000*i/(series.length-1),200-200*n/ceiling]);
  const isMessages=graph.id==='messagesGraph';
  const shade=isMessages?'#ff8b98':'#ff465c';
  // Horizontal tangents prevent overshoot between daily samples.
  let path = 'M'+points[0];
  points.slice(1).forEach(([x,y],i)=>{
    const [px,py] = points[i], mid = (px+x)/2;
    path += ' C'+[mid,py,mid,y,x,y].join(' ');
  });
  graph.innerHTML = '<svg viewBox="0 0 1000 200" preserveAspectRatio="none" aria-hidden="true">'+
    '<defs><linearGradient id="'+fade+'" x2="0" y2="1"><stop stop-color="'+shade+'" stop-opacity=".36"/><stop offset="1" stop-color="'+shade+'" stop-opacity=".02"/></linearGradient></defs>'+
    '<path fill="url(#'+fade+')" stroke="none" d="'+path+' L1000 200 H0Z"/>'+
    '<path class="curve" pathLength="1" vector-effect="non-scaling-stroke" d="'+path+'"/></svg>';
  for (let i=0;i<5;i++) {
    const tick = node('small',fmt(ceiling*(4-i)/4));
    tick.style.top = i*25+'%';
    graph.append(tick);
  }
  const dot = node('i');
  const guide = node('span','','graph-guide');
  graph.append(guide,dot);
  const day = i=>data.minutes ? dateAt(data,i).slice(11) : new Date(dateAt(data,i)).toLocaleDateString('ru',{month:'short',day:'numeric',timeZone:'UTC'});
  card.querySelector('.line:last-child small').textContent = day(0);
  card.querySelector('.line:last-child small:last-child').textContent = data.minutes ? day(series.length) : day(series.length-1);
  card.querySelector('.interval').textContent = data.minutes ? 'Интервал '+data.minutes+' мин · UTC' : 'По дням · UTC';
  const last = series.length - 1;
  let index;
  graph.setAttribute('aria-valuemax',last);
  function place(position) {
    position = Math.max(0,Math.min(last,position));
    const left = Math.min(Math.floor(position),last-1);
    // Invert the horizontal component of the cubic drawn above.
    // Its two control points are both halfway across the interval.
    const x = position-left;
    let low = 0, high = 1;
    for (let i=0;i<15;i++) {
      const t = (low+high)/2;
      if (1.5*t*(1-t)+t**3 < x) low = t;
      else high = t;
    }
    const weight = low*low*(3-2*low);
    const y = points[left][1]*(1-weight)+points[left+1][1]*weight;
    guide.style.left = dot.style.left = 100*position/last+'%';
    dot.style.top = y/2+'%';

    // Only the marker is interpolated. Counts always come from a real bucket.
    const nearest = Math.round(position);
    if (nearest===index) return;
    index = nearest;
    const label = day(index)+(data.minutes ? '–'+day(index+1) : '')+' · '+fmt(series[index]);
    card.querySelector('output').textContent = label;
    graph.setAttribute('aria-valuenow',index);
    graph.setAttribute('aria-valuetext',label);
  }
  function track(event) {
    const rect = graph.getBoundingClientRect();
    place(last*(event.clientX-rect.left)/rect.width);
  }
  graph.onpointerdown = event => {
    if (!event.isPrimary || event.button!==0 || event.target.closest('audio,video')) return;
    graph.setPointerCapture(event.pointerId);
    track(event);
  };
  graph.onpointermove = event => {
    if (graph.hasPointerCapture(event.pointerId) ||
        (event.pointerType==='mouse' && !event.buttons)) track(event);
  };
  graph.onpointerup = event => {
    if (graph.hasPointerCapture(event.pointerId)) track(event);
  };
  graph.onkeydown = event => {
    const next = {ArrowLeft:index-1,ArrowRight:index+1,ArrowUp:index+1,ArrowDown:index-1,Home:0,End:last}[event.key];
    if (typeof next==='number') {
      event.preventDefault();
      place(next);
    }
  };
  place(series.indexOf(Math.max(...series)));
}

function statLine(symbol,label,value) {
  const line = node('div','','stat');
  line.append(icon(symbol),label,node('b',value));
  return line;
}

const totalOf = values => values.reduce((a,b)=>a+b,0);
let selectedKind = '';

function dashboard(data) {
  const analytics = tab==='analytics';
  const allowed = data.total-data.blocked;
  const unit=data.minutes ? 'за интервал' : 'в день';
  $('#average').textContent='В среднем '+(totalOf(data.users)/data.users.length).toLocaleString('ru',{maximumFractionDigits:1})+' '+unit;
  const incoming = totalOf(data.messages);
  const metrics = [
    ['users','Пользователи',data.total,'всего в базе',()=>navigate('people')],
    ['user-round-plus','Регистрации',totalOf(data.users),'за период',()=>$('#registrations').scrollIntoView()],
    ['messages-square','Входящие',incoming,'за период',()=>$('#incoming').scrollIntoView()],
    ['activity','Активные',data.accounts,'за период',()=>$('#leaders').scrollIntoView()]
  ];
  $('#metrics').replaceChildren(...metrics.map(([symbol,title,n,sub,action])=>{
    const card = node('button','','metric');
    const label = node('div');
    label.append(icon(symbol),title);
    const value=node('strong',fmt(n));
    value.title=fmt(n);
    card.append(label,value,node('small',sub),icon('arrow-up-right','jump'));
    card.onclick = action;
    return card;
  }));
  plot($('#graph'),data,data.users);
  const types = Object.entries(data.by_type).map(([key,buckets])=>[key,totalOf(Object.values(buckets))])
    .sort((a,b)=>b[1]-a[1]);
  const names = new Map(Object.entries(data.labels));
  for (const [key] of types) if (!names.has(key)) names.set(key,key);
  const choices = new Map([['','Все типы'],...[...names].sort((a,b)=>a[1].localeCompare(b[1],'ru'))]);
  if (!choices.has(selectedKind)) selectedKind='';
  function drawMessages(kind) {
    selectedKind=kind;
    const series = kind ? data.messages.map((_,i)=>data.by_type[kind]?.[i] ?? 0) : data.messages;
    plot($('#messagesGraph'),data,series);
    prepareReport(data,series,choices.get(kind));
  }
  $('#kind').replaceChildren();
  const kindPicker = picker($('#kind'),'Тип сообщения',drawMessages,choices);
  kindPicker.select(selectedKind);
  drawMessages(selectedKind);

  $('#leaders').replaceChildren(node('h3','Лидеры активности'),
    node('em','Входящие и исходящие сообщения за период'));
  if (!data.leaders.length) $('#leaders').append(node('p','За период нет сообщений.'));
  data.leaders.forEach((user,index)=>{
    const link = node('button','','line');
    const name=[user.first_name,user.last_name].filter(Boolean).join(' ') || user.username || 'ID '+user.telegram_id;
    const info=node('span','','info');
    info.append(node('b',name),node('span','','track'));
    const bar=node('i');
    bar.style.width=100*user.n/data.leaders[0].n+'%';
    info.lastChild.append(bar);
    link.append(node('small',index+1),avatar(user),info,node('b',fmt(user.n)),icon('chevron-right'));
    link.onclick=()=>navigate('people',String(user.telegram_id));
    $('#leaders').append(link);
  });
  const meter = node('div','','meter');
  for (let i=0;i<24;i++) {
    const segment = node('i','',i<Math.round(24*allowed/(data.total||1))?'lit':'');
    segment.style.animationDelay = i*22+'ms';
    meter.append(segment);
  }
  const blocked=node('button','Заблокированы · '+fmt(data.blocked),'blocked-list');
  blocked.onclick=()=>navigate('people','','blocked');
  $('#health').replaceChildren(node('h3','Доступ к боту'),node('em','Доля пользователей без блокировки'),meter,
    node('strong',data.total ? (100*allowed/data.total).toFixed(1)+'%' : '—'),
    statLine('shield-check','Без блокировки',fmt(allowed)),blocked);

  const peak = values=>Math.max(...values) ? dateAt(data,values.indexOf(Math.max(...values)))+' · '+fmt(Math.max(...values)) : '—';
  $('#insights').replaceChildren(node('h3','Пики активности'),node('em','За выбранный период · UTC'),
    statLine('user-round-plus','Регистрации',peak(data.users)),
    statLine('messages-square','Входящие',peak(data.messages)),
    statLine('layers','Всего сообщений в базе',fmt(data.stored)));
  $('#groupTitle').textContent = analytics ? 'Типы входящих за период':'Языки аудитории';
  const groups = analytics ? types : data.languages;
  $('#groups').replaceChildren();
  if (!groups.length) $('#groups').append(node('p','Пока нет данных'));
  for (const [key,n] of groups) {
    const percent = n*100/(analytics?incoming:data.total);
    const line = node('div','','line');
    line.append(node('b',analytics?names.get(key):key.toUpperCase()),node('small',fmt(n)+' · '+percent.toFixed(1)+'%'));
    const track = node('div','','track');
    const fill = node('i');
    fill.style.width = percent+'%';
    track.append(fill);
    $('#groups').append(line,track);
  }
  $('#dashboard').classList.toggle('analytics',analytics);
  $('#dashboard').classList.toggle('no-leaders',!analytics && !$('#showLeaders').checked);
  $('#leaders h3').prepend(icon('activity'));
  $('#groupTitle').prepend(icon(analytics?'messages-square':'globe'));
  $('#health h3').prepend(icon('shield-check'));
  $('#insights h3').prepend(icon('chart-no-axes-combined'));
  $('#reports').hidden=!analytics;
  $('#health').hidden=analytics;
  $('#leaders').hidden=!analytics && !$('#showLeaders').checked;
  if ($('#leaders').hidden) $('#metrics').lastChild.onclick=()=>navigate('analytics');
  $('#dashboard').hidden = false;
}

function prepareReport(data,series,kind) {
  const rows = data.users.map((n,i)=>[dateAt(data,i),n,series[i]]);
  const table = node('table');
  const headings = [data.minutes ? 'Начало интервала (UTC, '+data.minutes+' мин)' : 'Дата','Регистрации','Входящие · '+kind];
  for (const [i,values] of [headings,...rows.slice().reverse()].entries()) {
    const tr = node('tr');
    tr.append(...values.map(v=>node(i?'td':'th',v)));
    table.append(tr);
  }
  $('#reports').replaceChildren(node('h3','Динамика за период'),table);
  $('#reports').scrollTop=0;
  $('#export').onclick = () => {
    const csv = [headings,...rows].map(row=>row.join(';')).join('\r\n');
    const a = node('a');
    a.href = URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'}));
    a.download = 'darkvion-'+data.start.slice(0,10)+'-'+days.value+'.csv';
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  };
  $('#share').onclick = () => {
    const text = 'Darkvion · '+rows[0][0]+' — '+(data.minutes ? dateAt(data,rows.length)+' UTC' : rows.at(-1)[0])+'\nРегистрации: '+data.users.reduce((a,b)=>a+b)+'\nВходящие ('+kind+'): '+totalOf(series);
    const title = node('h2','Сводка');
    title.id = 'name';
    const preview = node('div',text,'preview');
    const actions = node('div','','actions');
    function action(symbol,label,handler) {
      const button = node('button');
      button.append(icon(symbol),label);
      button.onclick = handler;
      actions.append(button);
    }
    const feedback = node('p');
    feedback.setAttribute('role','status');
    action('copy','Копировать',async () => {
      try {
        await navigator.clipboard.writeText(text);
        feedback.textContent = 'Сводка скопирована';
      } catch {
        feedback.textContent = 'Выделите текст сводки и скопируйте вручную.';
      }
    });
    if (navigator.share) action('share-2','Поделиться',async () => {
      try { await navigator.share({text}); }
      catch (error) {
        if (error.name!=='AbortError') feedback.textContent = 'Не удалось отправить сводку.';
      }
    });
    action('download','CSV',$('#export').onclick);
    $('article').replaceChildren(title,preview,actions,feedback);
    dialog.showModal();
    tg?.BackButton?.show();
  };
}

const periods = new Map([
  ['1h','1 час'], ['3h','3 часа'], ['6h','6 часов'], ['12h','12 часов'],
  ['1','1 день'], ['3','3 дня'], ['7','7 дней'], ['14','14 дней'],
  ['30','30 дней'], ['90','90 дней'], ['180','180 дней'], ['365','365 дней']
]);

let openPicker;
document.addEventListener('click',event => {
  if (openPicker && !openPicker.root.contains(event.target)) openPicker.close();
});

function picker(root, label, onChange, options=periods) {
  const trigger = node('button', '', 'trigger');
  const menu = node('div', '', 'choices');
  const caption = node('span');
  root.classList.add('picker');
  if (options===periods) {
    menu.classList.add('period-grid');
    trigger.append(icon('clock-3'));
  }
  if (root.id==='kind') {
    const find=node('input');
    find.type='text';
    find.inputMode='search';
    find.placeholder='Найти тип…';
    find.setAttribute('aria-label','Найти тип сообщения');
    find.oninput=()=>{
      const query=find.value.toLowerCase().trim();
      for (const button of menu.querySelectorAll('button')) {
        button.hidden=!(button.textContent+' '+button.value).toLowerCase().includes(query);
      }
    };
    menu.append(find);
  }
  trigger.append(caption,icon('chevron-right','caret'));
  trigger.setAttribute('aria-controls',root.id+'-choices');
  menu.id = root.id+'-choices';
  root.append(trigger,menu);
  let current;
  function close() {
    menu.hidden = true;
    trigger.setAttribute('aria-expanded','false');
    if (openPicker?.root===root) openPicker=null;
  }
  function select(value) {
    current = options.has(value) ? value : '7';
    caption.textContent = options.get(current);
    trigger.setAttribute('aria-label',label+': '+caption.textContent);
    for (const option of menu.querySelectorAll('button')) option.setAttribute('aria-pressed',String(option.value===current));
    close();
  }
  for (const [value,text] of options) {
    const option = node('button',text);
    option.value = value;
    if (options!==periods) option.append(icon('check'));
    option.onclick = () => {
      select(value);
      trigger.focus({preventScroll:true});
      onChange(value);
    };
    menu.append(option);
  }
  trigger.onclick = () => {
    if (!menu.hidden) return close();
    openPicker?.close();
    openPicker = {root,close};
    menu.hidden = false;
    const find=menu.querySelector('input');
    if (find) { find.value=''; find.oninput(); menu.scrollTop=0; }
    trigger.setAttribute('aria-expanded','true');
    const box = root.getBoundingClientRect();
    const bottom = root.closest('dialog')?.getBoundingClientRect().bottom ?? innerHeight;
    menu.classList.toggle('above',bottom-box.bottom < menu.offsetHeight+10 && box.top>menu.offsetHeight);
  };
  root.onkeydown = event => {
    if (event.key==='Escape' && !menu.hidden) {
      event.preventDefault();
      close();
      trigger.focus();
    }
  };
  root.onfocusout = event => {
    if (event.relatedTarget && !root.contains(event.relatedTarget)) close();
  };
  return {select, get value() { return current; }};
}

const dateField=$('#date');
dateField.max=new Date().toISOString().slice(0,10);
function resetDate() {
  dateField.value='';
  load();
}
dateField.onchange=()=>{
  if (!dateField.validity.valid) { dateField.value=''; }
  load();
};
$('#clearDate').onclick=resetDate;
const days = picker($('#days'),'Период',resetDate);
const defaultDays = picker($('#period'),'Период при открытии',applyPreferences);
const supportAdminFilter = picker($('#supportFilter'),'Статус обращения',()=>load(),new Map([
  ['all','Все статусы'],['open','Открытые'],['closed','Закрытые']
]));
supportAdminFilter.select('all');
const filterPicker = picker($('#filter'),'Фильтр',()=>load(),new Map([
  ['','Все'],['today','Сегодня'],['allowed','Без блокировки'],['blocked','Блокировка']
]));
const sortPicker = picker($('#sort'),'Сортировка',()=>load(),new Map([
  ['','Сначала новые'],['old','Сначала старые'],['activity','По активности'],['name','По имени']
]));
filterPicker.select('');
sortPicker.select('');
$('.brand').onclick = () => navigate('home');

// Keep one-finger scrolling in Telegram WebViews, including iOS.
document.addEventListener('touchmove',event => {
  if (event.touches.length>1) event.preventDefault();
},{passive:false});
document.addEventListener('gesturestart',event=>event.preventDefault(),{passive:false});
document.addEventListener('wheel',event=>{
  if (event.ctrlKey) event.preventDefault();
},{passive:false});

function preferences(reset=false) {
  let prefs = {};
  if (!reset) {
    try { prefs = JSON.parse(localStorage.getItem('darkvion')) || {}; } catch {}
  }
  $('#motion').checked = prefs.motion!==false;
  $('#compact').checked = !!prefs.compact;
  $('#showLeaders').checked = prefs.showLeaders!==false;
  defaultDays.select(prefs.period);
  applyPreferences();
}
function applyPreferences() {
  const motion = $('#motion').checked, compact = $('#compact').checked, period = defaultDays.value;
  document.body.classList.toggle('still',!motion);
  document.body.classList.toggle('compact',compact);
  days.select(period);
  try { localStorage.setItem('darkvion',JSON.stringify({motion,compact,period,showLeaders:$('#showLeaders').checked})); }
  catch { statusText.textContent = 'Сохранение на устройстве недоступно.'; }
}
preferences();
$('#settings').onchange = applyPreferences;
$('#reset').onclick = () => preferences(true);
$('#gear').onclick = () => navigate('settings');
const mobile = matchMedia('(max-width:800px)');
function setMenu(open) {
  document.body.classList.toggle('toggle',mobile.matches===open);
  $('#menu').setAttribute('aria-expanded',open);
  $('#other').setAttribute('aria-expanded',open);
  $('nav').inert = !open;
}
setMenu(!mobile.matches);
mobile.addEventListener('change',()=>setMenu(!mobile.matches));
$('#menu').onclick = () => setMenu($('nav').inert);
$('#other').onclick=()=>setMenu(true);
const accountName=[tg?.initDataUnsafe?.user?.first_name,tg?.initDataUnsafe?.user?.last_name].filter(Boolean).join(' ');
if (accountName) $('.profile b').textContent=accountName;
$('#shade').onclick = () => setMenu(false);
document.addEventListener('keydown',event=>{
  if (event.key==='Escape' && mobile.matches && !dialog.open) setMenu(false);
});

const mode=$('#maintenance'), applyMode=$('#applyMode');
let savingMode=false;
function displayMode(enabled) {
  mode.checked=enabled;
  mode.disabled=savingMode;
  applyMode.hidden=true;
  mode.onchange=()=>{
    applyMode.hidden=mode.checked===enabled;
    applyMode.textContent=mode.checked?'Включить техработы':'Завершить техработы';
  };
}
applyMode.onclick=async ()=>{
  savingMode=true;
  mode.disabled=applyMode.disabled=true;
  try {
    await request('settings',{method:'PATCH',headers:{...headers,'Content-Type':'application/json'},
      body:JSON.stringify({maintenance_mode:mode.checked})});
    if (tab==='settings') load();
  } catch (error) {
    if (tab==='settings') {
      statusText.textContent=error.message;
      mode.disabled=false;
    }
  } finally {
    savingMode=false;
    applyMode.disabled=false;
  }
};

// Touch WebViews can keep :hover and restore focus after a dialog closes.
document.addEventListener('pointerdown',()=>{
  document.body.classList.remove('keyboard','hovering');
},true);
document.addEventListener('pointermove',event=>{
  if (event.pointerType==='mouse' && !event.buttons) document.body.classList.add('hovering');
});
document.addEventListener('keydown',event=>{
  if (event.key==='Tab' || event.key.startsWith('Arrow')) document.body.classList.add('keyboard');
},true);

async function load(append=false) {
  clearTimeout(timer);
  controller?.abort();
  controller = new AbortController();
  const {signal} = controller;
  const people = ['people','team'].includes(tab);
  const overview=tab==='home' || tab==='analytics';
  $('#settings').hidden = tab!=='display';
  $('#project').hidden = tab!=='settings';
  $('#broadcast').hidden=tab!=='broadcast';
  $('#support').hidden=tab!=='support';
  if (tab!=='support') clearSupportAdmin();
  $('#promos').hidden=tab!=='promos';
  $('#payments').hidden=tab!=='payments';
  $('#calendar').hidden = !overview;
  $('#clearDate').hidden = !dateField.value;
  const selectedDate=dateField.value;
  $('#dateLabel').textContent=selectedDate ? selectedDate.split('-').reverse().join('.') : 'Выбрать дату';
  $('#days .trigger span').textContent=selectedDate?'Период':periods.get(days.value);
  for (const option of document.querySelectorAll('#days .choices button')) {
    option.setAttribute('aria-pressed',String(!selectedDate && option.value===days.value));
  }
  $('#days .trigger').setAttribute('aria-label',selectedDate?'Перейти к периоду':'Период: '+periods.get(days.value));
  $('#reports').hidden = true;
  $('#toolbar').hidden = !overview;
  $('#export').disabled = $('#share').disabled = true;
  $('.crumb b').textContent = labels[tab];
  $('#subtitle').textContent = {
    home:'Аудитория и активность Telegram-бота',analytics:'Типы входящих и отчёт по интервалам',
    people:'Профили, роли и уведомления',team:'Владелец и администраторы бота',
    support:'Сообщения пользователей из Mini App',broadcast:'Сообщения пользователям Telegram',promos:'Подписки в подарок и скидки на Premium',payments:'Оплата подписок Darkvion Premium',
    settings:'Управление работой бота',display:'Внешний вид панели на этом устройстве'
  }[tab];
  $('h1').textContent = labels[tab];
  document.querySelectorAll('[data-tab]').forEach(button=>{
    button.classList.toggle('selected',button.dataset.tab===tab);
    if (button.dataset.tab===tab) button.setAttribute('aria-current','page');
    else button.removeAttribute('aria-current');
  });
  $('#other').classList.toggle('selected',!$('#dock .selected[data-tab]'));
  $('#filters').hidden = !people;
  $('#days').hidden = people;
  $('#dashboard').hidden = $('#caption').hidden = $('#columnNames').hidden = more.hidden = true;
  refresh.classList.add('busy');
  statusText.textContent = tab==='support' ? '' : 'Загрузка…';
  statusText.classList.add('loading');
  if (!append) {
    photos.disconnect();
    list.replaceChildren();
  }
  try {
    if (tab==='support') await loadSupportAdmin();
    if (tab==='broadcast') await loadBroadcast(signal);
    if (tab==='promos') await loadPromos(signal);
    if (tab==='payments') await loadPayments(signal);
    if (tab==='display') { statusText.textContent=''; return; }
    if (tab==='settings') {
      $('#maintenance').disabled=true;
      $('#applyMode').hidden=true;
      const result=await request('settings',{signal});
      if (signal.aborted) return;
      displayMode(result.maintenance_mode);
    }
    const params = new URLSearchParams({q:search.value,offset:list.childElementCount,
      scope:tab,filter:filterPicker.value,sort:sortPicker.value});
    const [stats,users] = await Promise.all([
      overview ? request('stats?'+new URLSearchParams({days:days.value,date:selectedDate}),{signal}) : null,
      !(people || tab==='home') ? null : request('users?'+params,{signal})
    ]);
    if (signal.aborted) return;
    $('#sync').textContent = 'Обновлено '+new Date().toLocaleTimeString('ru',{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false});
    if (stats) {
      $('#export').disabled = $('#share').disabled = false;
      dashboard(stats);
    }
    if (users) {
      $('#caption').hidden = false;
      $('#columnNames').hidden = !users.total;
      $('#caption h3').textContent = people ? 'Найдено · '+fmt(users.total) : 'Последние регистрации';
      $('#all').hidden = people;
      list.append(...(people ? users.items : users.items.slice(0,5)).map(row));
      more.hidden = !people || !users.more;
    }
    statusText.textContent = users && !users.total ? 'Пользователи не найдены.' : '';
  } catch (error) {
    if (!signal.aborted) {
      list.replaceChildren();
      statusText.textContent = error.message;
    }
  } finally {
    if (!signal.aborted) {
      refresh.classList.remove('busy');
      statusText.classList.remove('loading');
    }
  }
}
document.querySelectorAll('[data-tab]').forEach(button=>{
  button.onclick = () => navigate(button.dataset.tab);
});
$('#all').onclick = () => navigate('people');

search.oninput = () => {
  controller?.abort();
  clearTimeout(timer);
  more.hidden = true;
  timer = setTimeout(load,250);
};
refresh.onclick = () => load();
more.onclick = () => load(true);
$('#close').onclick = () => dialog.close();
dialog.onclick = event => { if (event.target === dialog) dialog.close(); };
dialog.onclose = () => {
  chatRequest?.abort();
  chatBack = null;
  $('article').replaceChildren();
  openPicker?.close();
  tg?.BackButton?.hide();
};
tg?.BackButton?.onClick(() => {
  if (sheet.open) sheet.close();
  else if (chatBack) chatBack();
  else dialog.close();
});
load();
