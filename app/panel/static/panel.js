const $ = selector => document.querySelector(selector);
const tg = window.Telegram?.WebApp;
const list = $('#list'), search = $('input[type=search]'), dialog = $('dialog');
const statusText = $('p'), refresh = $('#refresh'), more = $('#more');
const roles = { user: 'Пользователь', owner: 'Владелец', admin: 'Администратор' };
const dates = new Intl.DateTimeFormat('ru', { dateStyle: 'short', timeStyle: 'short' });
tg?.ready();
tg?.expand();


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

function avatar(user) {
  const initials = [user.first_name, user.last_name].map(s => Array.from(s || '')[0]).join('');
  const el = node('span', initials.toUpperCase(), 'avatar');
  if (!initials) el.append(icon('users'));
  el.style.setProperty('--h', [358,15,330,32,340][user.telegram_id % 5]);
  return el;
}

function details(user, name) {
  const article = $('article');
  const title = node('h2', name);
  title.id = 'name';
  article.replaceChildren(avatar(user), title, node('em', user.username ? '@'+user.username : 'Без username'));
  for (const [symbol, label, value] of [
    ['hash', 'Telegram ID', user.telegram_id],

    ['badge-check', 'Статус', user.is_blocked ? 'Заблокирован' : 'Не заблокирован'],

    ['calendar-days', 'Регистрация', dates.format(new Date(user.created_at))],
    ['clock-3', 'Активность', dates.format(new Date(user.last_activity))]
  ]) {
    const field = node('footer');
    field.append(icon(symbol), label, node('span', value));
    article.append(field);
  }
  controls(article, user);
  dialog.showModal();
  tg?.BackButton?.show();
}

function row(user, index) {
  const name = [user.first_name, user.last_name].filter(Boolean).join(' ') || 'Без имени';
  const button = node('button', '', 'row');
  button.style.animationDelay = Math.min(index, 8)*32 + 'ms';
  const info = node('span', '', 'info');
  info.append(node('b', name), node('em', (user.username ? '@'+user.username+' · ' : '')+'ID '+user.telegram_id));
  button.append(avatar(user), info);
  if (user.is_blocked) button.append(icon('circle-slash', 'blocked'));
  else if (user.role !== 'user') button.append(icon('shield-check', 'badge'));
  button.append(icon('chevron-right'));
  button.onclick = () => details(user, name);
  return button;
}

const headers = {'X-Telegram-Init-Data': tg?.initData || ''};
const labels = Object.fromEntries([...document.querySelectorAll('nav button')].map(b=>[b.dataset.tab,b.textContent]));
const fmt = n => n.toLocaleString('ru');
let tab = 'home', controller, timer;

async function request(path, options) {
  const res = await fetch('/api/' + path, {headers, ...options});
  if (res.status === 401) throw Error('Откройте панель заново через /admin в Telegram.');
  if (res.status === 403) throw Error('Доступ запрещён.');
  if (!res.ok) throw Error('Ошибка сервера. Обновите данные.');
  if (res.status !== 204) return res.json();
}

function controls(article, user) {
  const changes = {};
  const actions = node('div', '', 'actions');
  const copy = node('button','Скопировать ID');
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(String(user.telegram_id));
      copy.textContent = 'Скопировано';
    } catch { copy.textContent = user.telegram_id; }
  };
  actions.append(copy);
  const editable = !user.owner && user.role !== 'owner';
  const save = node('button','Сохранить','primary');
  save.disabled = true;
  const notice = node('p');
  let confirming = false;
  for (const [label, key, values] of [
    ['Сообщений в базе','stored'],
    ['Обновлено','updated_at'],
    ['Роль в базе','role',{user:'Пользователь',admin:'Администратор'}],
    ['Язык бота','language_code',{ru:'Русский',en:'English'}],
    ['Уведомлять об изменениях','notify_on_edit'],
    ['Уведомлять об удалении','notify_on_delete'],
    ['Блокировать команды и кнопки','is_blocked']
  ]) {
    const field = node('footer',label);
    const value = user[key];
    const control = node('span');
    if (editable && (values || typeof value === 'boolean')) {
      const input = node(values ? 'select':'input');
      input.setAttribute('aria-label',label);
      if (values) {
        for (const [id,text] of Object.entries(values)) input.add(new Option(text,id));
        if (!(value in values)) input.add(new Option(value,value));
        input.value = value;
      } else {
        input.type = 'checkbox';
        input.checked = value;
      }
      input.onchange = () => {
        confirming = false;
        notice.textContent = '';
        save.textContent = 'Сохранить';
        const next = values ? input.value : input.checked;
        if (next === value) delete changes[key];
        else changes[key] = next;
        save.disabled = !Object.keys(changes).length;
      };
      control.append(input);
    } else {
      control.textContent = key === 'updated_at' ? dates.format(new Date(value)) :
        typeof value === 'boolean' ? (value ? 'Да':'Нет') : values?.[value] || value;
    }
    field.append(control);
    article.append(field);
  }
  if (editable) actions.append(save);
  save.onclick = async () => {
    if (!confirming) {
      confirming = true;
      save.textContent = 'Подтвердить';
      notice.textContent = 'Применить изменения для ID '+user.telegram_id+'?';
      return;
    }
    article.querySelectorAll('input,select').forEach(el => el.disabled = true);
    save.disabled = true;
    try {
      await request('users/'+user.telegram_id, {
        method:'PATCH', headers:{...headers,'Content-Type':'application/json'},
        body: JSON.stringify(changes)
      });
      if (article.contains(save)) dialog.close();
      load();
    } catch (e) {
      if (!article.contains(save)) return;
      article.querySelectorAll('input,select').forEach(el => el.disabled = false);
      notice.textContent = e.message;
      save.disabled = false;
    }
  };
  article.append(actions,notice);
  dialog.scrollTop = 0;
}

function navigate(next, query='', filter='') {
  if (innerWidth<=800) document.body.classList.remove('toggle');
  tab = next;
  if (tab==='team') filter='admins';
  if (tab==='blocked') filter='blocked';
  search.value = query;
  $('#filter').value = filter;
  window.scrollTo(0,0);
  load();
}

function dateAt(data,i) {
  const d = new Date(data.start+'T00:00:00Z');
  d.setUTCDate(d.getUTCDate()+i);
  return d.toISOString().slice(0,10);
}

function plot(data,series) {
  const graph = $('#graph');
  const ceiling = Math.ceil(Math.max(1,...series)/4)*4;
  const points = series.map((n,i)=>[1000*i/(series.length-1),200-200*n/ceiling]);
  // Horizontal tangents prevent overshoot between daily samples.
  let path = 'M'+points[0];
  points.slice(1).forEach(([x,y],i)=>{
    const [px,py] = points[i], mid = (px+x)/2;
    path += ' C'+[mid,py,mid,y,x,y].join(' ');
  });
  graph.innerHTML = '<svg viewBox="0 0 1000 200" preserveAspectRatio="none" aria-hidden="true">'+
    '<defs><linearGradient id="fade" x2="0" y2="1"><stop stop-color="#ff314b" stop-opacity=".36"/><stop offset="1" stop-color="#ff314b" stop-opacity=".02"/></linearGradient></defs>'+
    '<path fill="url(#fade)" stroke="none" d="'+path+' L1000 200 H0Z"/>'+
    '<path class="curve" pathLength="1" vector-effect="non-scaling-stroke" d="'+path+'"/></svg>';
  for (let i=0;i<5;i++) {
    const tick = node('small',fmt(ceiling*(4-i)/4));
    tick.style.top = i*25+'%';
    graph.append(tick);
  }
  const dot = node('i');
  graph.append(dot);
  const day = i=>new Date(dateAt(data,i)).toLocaleDateString('ru',{month:'short',day:'numeric',timeZone:'UTC'});
  $('#first').textContent = day(0);
  const buttons = series.map((n,i)=>{
    const b = node('button');
    b.title = day(i)+' · '+fmt(n);
    b.setAttribute('aria-label',b.title);
    b.onclick = b.onpointerenter = b.onfocus = () => {
      dot.style.left = points[i][0]/10+'%';
      dot.style.top = points[i][1]/2+'%';
      $('output').textContent = b.title;
    };
    return b;
  });
  graph.append(...buttons);
  buttons[series.indexOf(Math.max(...series))].click();
}

function statLine(symbol,label,value) {
  const line = node('div','','stat');
  line.append(icon(symbol),label,node('b',value));
  return line;
}

function dashboard(data) {
  const traffic = tab==='traffic';
  const series = traffic ? data.messages : data.users;
  const sum = series.reduce((a,b)=>a+b,0);
  const allowed = data.total-data.blocked;
  const metrics = traffic ? [
    ['messages-square','Сообщений',data.stored,'всего в базе'],
    ['calendar-days','За период',sum,'сохранено'],
    ['users','Аккаунтов',data.accounts,'за период'],
    ['layers','Типов',data.types.length,'за период']
  ] : [
    ['users','Пользователи',data.total,'всего в базе','people'],
    ['user-round-plus','Регистрации',sum,'за период','people'],
    ['messages-square','Сообщения',data.stored,'всего в базе','traffic'],
    ['ban','Блокировки',data.blocked,'сейчас','blocked']
  ];
  $('#metrics').replaceChildren(...metrics.map(([symbol,title,n,sub,target])=>{
    const card = node(target?'button':'div','','metric');
    const label = node('div');
    label.append(icon(symbol),title);
    card.append(label,node('strong',fmt(n)),node('small',sub));
    if (target) card.onclick = () => navigate(target);
    return card;
  }));
  $('#chartTitle').textContent = traffic ? 'Сохранённые сообщения':'Регистрации';
  $('#sum').textContent = fmt(sum)+' за период';
  plot(data,series);
  const meter = node('div','','meter');
  for (let i=0;i<24;i++) {
    const segment = node('i','',i<Math.round(24*allowed/(data.total||1))?'lit':'');
    segment.style.animationDelay = i*22+'ms';
    meter.append(segment);
  }
  $('#health').replaceChildren(node('h3','Доступ к боту'),node('em','Доля пользователей без блокировки'),meter,
    node('strong',data.total ? (100*allowed/data.total).toFixed(1)+'%' : '—'),
    statLine('shield-check','Без блокировки',fmt(allowed)),statLine('ban','Заблокированы',fmt(data.blocked)));
  const peak = Math.max(...series);
  $('#insights').replaceChildren(node('h3','Сводка за период'),node('em',traffic?'Сохранённые сообщения':'Новые пользователи'),
    statLine('calendar-days','Сегодня',fmt(series.at(-1))),
    statLine('activity','В среднем за день',(sum/series.length).toLocaleString('ru',{maximumFractionDigits:1})),
    statLine('chart-no-axes-combined','Максимум за день',fmt(peak)));
  $('#groupTitle').textContent = traffic ? 'Типы за период':'Языки аудитории';
  const groups = traffic ? data.types : data.languages;
  $('#groups').replaceChildren();
  if (!groups.length) $('#groups').append(node('p','Пока нет данных'));
  for (const [key,n] of groups) {
    const percent = n*100/(traffic?sum:data.total);
    const line = node('div','','line');
    line.append(node('b',key.toUpperCase()),node('small',fmt(n)+' · '+percent.toFixed(1)+'%'));
    const track = node('div','','track');
    const fill = node('i');
    fill.style.width = percent+'%';
    track.append(fill);
    $('#groups').append(line,track);
  }
  $('#leaders').replaceChildren();
  if (traffic) {
    $('#leaders').append(node('h3','По аккаунтам · топ 10'));
    if (!data.leaders.length) $('#leaders').append(node('p','За период нет сохранённых сообщений.'));
    for (const [id,n] of data.leaders) {
      const link = node('button','','line');
      link.append('ID '+id,node('b',fmt(n)),icon('arrow-up-right'));
      link.onclick = () => navigate('people',String(id));
      $('#leaders').append(link);
    }
  }
  $('#dashboard').hidden = false;
}

function prepareReport(data) {
  const rows = data.users.map((n,i)=>[dateAt(data,i),n,data.messages[i]]);
  const table = node('table');
  const headings = ['Дата','Регистрации','Сообщения'];
  for (const [i,values] of [headings,...rows.slice().reverse()].entries()) {
    const tr = node('tr');
    tr.append(...values.map(v=>node(i?'td':'th',v)));
    table.append(tr);
  }
  $('#reports').replaceChildren(table);
  $('#export').onclick = () => {
    const csv = [headings,...rows].map(row=>row.join(';')).join('\r\n');
    const a = node('a');
    a.href = URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'}));
    a.download = 'darkvion-'+data.start+'.csv';
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  };
  $('#share').onclick = async () => {
    const text = 'Darkvion · '+data.start+' — '+rows.at(-1)[0]+'\nРегистрации: '+data.users.reduce((a,b)=>a+b)+'\nСохранённые сообщения: '+data.messages.reduce((a,b)=>a+b);
    try {
      if (navigator.share) await navigator.share({text});
      else {
        await navigator.clipboard.writeText(text);
        $('#share').lastChild.textContent = 'Готово';
        setTimeout(() => { $('#share').lastChild.textContent = 'Сводка'; },1800);
      }
    } catch (e) { if (e.name!=='AbortError') statusText.textContent = text; }
  };
}

const periods = new Map([
  ['3','3 дня'], ['7','7 дней'], ['14','14 дней'], ['30','30 дней'], ['365','Год']
]);

function periodPicker(root, label, onChange) {
  const trigger = node('button', '', 'trigger');
  const menu = node('div', '', 'choices');
  const caption = node('span');
  trigger.append(icon('calendar-days'),caption,icon('chevron-right','caret'));
  trigger.setAttribute('aria-controls',root.id+'-choices');
  menu.id = root.id+'-choices';
  root.append(trigger,menu);
  let current;
  function show(open) {
    menu.hidden = !open;
    trigger.setAttribute('aria-expanded',String(open));
  }
  function select(value) {
    current = periods.has(value) ? value : '7';
    caption.textContent = periods.get(current);
    trigger.setAttribute('aria-label',label+': '+caption.textContent);
    for (const option of menu.children) {
      option.setAttribute('aria-pressed',String(option.value===current));
    }
    show(false);
  }
  for (const [value,text] of periods) {
    const option = node('button',text);
    option.value = value;
    option.append(icon('badge-check'));
    option.onclick = () => {
      select(value);
      trigger.focus({preventScroll:true});
      onChange();
    };
    menu.append(option);
  }
  trigger.onclick = () => show(menu.hidden);
  root.onkeydown = event => {
    if (event.key==='Escape') {
      show(false);
      trigger.focus();
    }
  };
  document.addEventListener('click',event => {
    if (!root.contains(event.target)) show(false);
  });
  root.onfocusout = event => {
    if (event.relatedTarget && !root.contains(event.relatedTarget)) show(false);
  };
  return {select, get value() { return current; }};
}

const days = periodPicker($('#days'),'Период',()=>load());
const defaultDays = periodPicker($('#period'),'Период при открытии',applyPreferences);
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
  defaultDays.select(prefs.period);
  applyPreferences();
}
function applyPreferences() {
  const motion = $('#motion').checked, compact = $('#compact').checked, period = defaultDays.value;
  document.body.classList.toggle('still',!motion);
  document.body.classList.toggle('compact',compact);
  days.select(period);
  try { localStorage.setItem('darkvion',JSON.stringify({motion,compact,period})); }
  catch { statusText.textContent = 'Сохранение на устройстве недоступно.'; }
}
preferences();
$('#settings').onchange = applyPreferences;
$('#reset').onclick = () => preferences(true);
$('#gear').onclick = () => navigate('settings');
$('#menu').onclick = () => document.body.classList.toggle('toggle');
$('#shade').onclick = () => document.body.classList.remove('toggle');

async function load(append=false) {
  clearTimeout(timer);
  controller?.abort();
  controller = new AbortController();
  const {signal} = controller;
  const people = ['people','team','blocked'].includes(tab);
  $('#filter').hidden = tab!=='people';
  $('#settings').hidden = tab!=='settings';
  $('#reports').hidden = true;
  $('#toolbar').hidden = people || tab==='settings';
  $('#export').disabled = $('#share').disabled = true;
  $('.crumb b').textContent = labels[tab];
  $('#subtitle').textContent = {
    home:'Аудитория и активность Telegram-бота',traffic:'Статистика сохранённых сообщений',
    reports:'Регистрации и сообщения по дням · экспорт CSV',people:'Профили, роли и уведомления',
    team:'Владелец и администраторы бота',blocked:'Ограниченный доступ к командам и кнопкам',
    settings:'Отображение панели и период статистики'
  }[tab];
  $('h1').textContent = labels[tab];
  document.querySelectorAll('nav button').forEach(button=>{
    button.classList.toggle('selected',button.dataset.tab===tab);
  });
  $('#filters').hidden = !people;
  $('#days').hidden = people;
  $('#dashboard').hidden = $('#caption').hidden = more.hidden = true;
  refresh.classList.add('busy');
  statusText.textContent = 'Загрузка…';
  if (!append) list.replaceChildren();
  try {
    if (tab==='settings') { statusText.textContent=''; return; }
    const params = new URLSearchParams({q:search.value,offset:list.childElementCount,
      filter:$('#filter').value,sort:$('#sort').value});
    const [stats,users] = await Promise.all([
      people ? null : request('stats?days='+days.value,{signal}),
      !(people || tab==='home') ? null : request('users?'+params,{signal})
    ]);
    if (signal.aborted) return;
    $('#sync').textContent = 'Обновлено '+new Date().toLocaleTimeString('ru',{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false});
    if (stats) {
      prepareReport(stats);
      $('#export').disabled = $('#share').disabled = false;
      if (tab==='reports') $('#reports').hidden=false;
      else dashboard(stats);
    }
    if (users) {
      $('#caption').hidden = false;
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
  } finally { if (!signal.aborted) refresh.classList.remove('busy'); }
}
document.querySelectorAll('nav button').forEach(button=>{
  button.onclick = () => navigate(button.dataset.tab);
});
$('#all').onclick = () => navigate('people');
for (const el of document.querySelectorAll('#filters select')) el.onchange = () => load();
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
dialog.onclose = () => tg?.BackButton?.hide();
tg?.BackButton?.onClick(() => dialog.close());
load();
