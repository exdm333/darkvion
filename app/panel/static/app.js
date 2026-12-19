const $ = selector => document.querySelector(selector);
const tg = window.Telegram?.WebApp;
const modal = $('dialog');
const back = tg?.BackButton;
const notice = $('#notice');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
let me, step=0, toastTimer, pending=false;
let en = tg?.initDataUnsafe?.user?.language_code?.startsWith('en') || false;
const t = (ru,english) => en ? english : ru;
const profileTitle = () => t('Профиль','Profile');
const helpTitle = () => t('Помощь','Help');
const aboutTitle = () => t('О нас','About');
const privacy = () => t(
  'Бот сохраняет сообщения выбранных чатов. Владелец сервиса может читать их в панели. Подключайте чаты с согласия участников.',
  'The bot stores messages from selected chats. The service owner can read them in the dashboard. Connect chats with the participants’ consent.'
);

function node(tag,text='',cls='') {
  const item=document.createElement(tag);
  item.textContent=text;
  item.className=cls;
  return item;
}

const symbols = $('#icons').content;
function drawIcon(svg,name) {
  const symbol=symbols.getElementById(name);
  if (svg.localName==='svg') svg.setAttribute('viewBox',symbol.getAttribute('viewBox'));
  svg.replaceChildren(...Array.from(symbol.children,child=>child.cloneNode(true)));
}
document.querySelectorAll('[data-icon]').forEach(svg=>drawIcon(svg,svg.dataset.icon));

function icon(name) {
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  drawIcon(svg,name);
  return svg;
}

function button(label,action,symbol,cls='action') {
  const item=node('button','',cls);
  if (symbol) item.append(icon(symbol));
  item.append(label);
  item.onclick=action;
  return item;
}

function toast(text) {
  clearTimeout(toastTimer);
  (modal.open ? modal : document.body).append(notice);
  notice.textContent=text;
  toastTimer=setTimeout(()=>notice.textContent='',3200);
}

async function copy(value) {
  try {
    await navigator.clipboard.writeText(value);
    toast(t('Скопировано','Copied'));
  } catch {
    window.prompt(t('Скопируйте вручную','Copy manually'),value);
  }
}

async function profileRequest(changes) {
  const response=await fetch('/api/me',{
    method:changes?'PATCH':'GET',
    headers:{'X-Telegram-Init-Data':tg.initData,'Content-Type':'application/json'},
    body:changes ? JSON.stringify(changes) : undefined
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

function problem(status) {
  if (status==='401' || status==='404') return t('Откройте приложение через /start в Telegram.','Open the app with /start in Telegram.');
  if (status==='429') return t('Слишком много счетов. Подождите минуту.','Too many invoices. Wait a minute.');
  if (status==='403') return t('Доступ ограничен.','Access restricted.');
  if (status==='503') return t('Идут технические работы. Попробуйте позже.','Maintenance in progress. Try again later.');
  return t('Не удалось связаться с сервером.','Could not reach the server.');
}

function syncBack() {
  if (step || modal.open || !account.hidden) back?.show();
  else back?.hide();
}

function sheet(title,...items) {
  $('#modalTitle').textContent=title;
  $('#body').replaceChildren(...items);
  if (!modal.open) modal.showModal();
  modal.scrollTop=0;
  syncBack();
}

function about() {
  sheet(aboutTitle(),node('p',t('Darkvion подключается к чатам Telegram и уведомляет вас об изменениях и удалениях сообщений.',
    'Darkvion connects to Telegram chats and notifies you about edited and deleted messages.')),
    node('p',privacy()),button(t('Как подключить','How to connect'),()=>go(1),'link-2'));
}

function help() {
  sheet(helpTitle(),
    button(t('Подключение бота','Connect the bot'),()=>go(1),'link-2'),
    button(t('Закрепление чата','Pin the chat'),()=>go(2),'pin'),
    button(profileTitle(),()=>{modal.close();profile();},'user-round'),
    button(aboutTitle(),about,'info'),
    node('p',t('Вернуться в приложение можно командой /app в личном чате с ботом.',
      'Send /app in the private chat with the bot to reopen this app.'),'fine'));
}

async function save(key,value) {
  if (pending) return;
  pending=true;
  const body=$('#body');
  body.inert=true;
  try {
    Object.assign(me,await profileRequest({[key]:value}));
    if (key==='language_code') {
      en=me.language_code==='en';
      render();
    }
    if (!account.hidden) {
      profileCard();
      document.title=profileTitle()+' · Darkvion';
    }
    if (modal.open && body.querySelector('.preferences')) {
      const toggle=body.querySelector('[data-key="'+key+'"]');
      if (toggle) toggle.setAttribute('aria-checked',me[key]);
      else if (key==='command_prefix') {
        body.querySelector('.commands').replaceWith(commandSettings());
        toast(t('Префикс сохранён','Prefix saved'));
      } else {
        const draft=body.querySelector('.commands input').value;
        const scroll=modal.scrollTop;
        openSettings();
        const input=body.querySelector('.commands input');
        input.value=draft;
        input.oninput();
        modal.scrollTop=scroll;
      }
    }
  } catch (error) {
    toast(problem(error.message));
  } finally {
    pending=false;
    body.inert=false;
  }
}

function commandSettings() {
  const block=node('div','','commands');
  const label=t('Префикс команд','Command prefix');
  const form=node('form','','field');
  const input=node('input');
  input.setAttribute('aria-label',label);
  input.autocomplete='off';
  input.placeholder='. / !';
  input.value=me.command_prefix || '';
  input.oninput=()=>{
    input.value=Array.from(input.value)[0] || '';
    update();
  };
  const submit=node('button',t('Сохранить','Save'));
  const reset=button(t('Сбросить','Reset'),()=>save('command_prefix',null),null,'');
  reset.type='button';
  reset.hidden=!me.command_prefix;
  const example=node('p','','fine');
  function update() {
    submit.disabled=input.value===(me.command_prefix || '') || /[\s\p{C}]/u.test(input.value);
    const prefix=input.value || '.';
    example.textContent=prefix+'calc 2+2 · '+prefix+'help -tb';
  }
  form.onsubmit=event=>{
    event.preventDefault();
    if (!submit.disabled) save('command_prefix',input.value || null);
  };
  update();
  form.append(input,reset,submit);
  block.append(node('h3',label),form,example,node('p',t(
    'Один символ. По умолчанию работают . и !. Флаг -tb отправляет только ответ в чат с ботом. Команда остаётся видна собеседнику.',
    'One character. Defaults are . and !. With -tb only the result goes to the bot chat. The original command stays visible.'
  ),'fine'));
  return block;
}

let errorStatus='401';
const account=$('#account');
const settingsTitle=()=>t('Настройки','Settings');
let avatarImage;

async function loadAvatar(placeholder) {
  try {
    const response=await fetch('/api/me/avatar',{headers:{'X-Telegram-Init-Data':tg.initData}});
    if (response.status!==200) return;
    const url=URL.createObjectURL(await response.blob());
    try {
      const photo=new Image();
      photo.alt='';
      photo.src=url;
      await photo.decode();
      placeholder.replaceChildren(photo);
    } finally { URL.revokeObjectURL(url); }
  } catch {
    // The user's initials remain visible when Telegram is unavailable.
  }
}

function profileCard() {
  const root=$('#accountContent');
  $('#accountTitle').textContent=profileTitle();
  $('#leaveAccount').ariaLabel=t('Назад','Back');
  if (!me) {
    root.replaceChildren(node('p',pending?t('Загрузка…','Loading…'):problem(errorStatus),'empty'));
    return;
  }
  const names=[me.first_name,me.last_name].filter(Boolean);
  if (!avatarImage) {
    const initials=names.map(part=>Array.from(part)[0]).join('').toUpperCase();
    avatarImage=node('div',initials,'portrait');
    if (!initials) avatarImage.append(icon('user-round'));
    loadAvatar(avatarImage);
  }
  const identity=node('div','','identity');
  identity.append(avatarImage,node('h1',names.join(' ') || profileTitle()));
  if (me.username) {
    const handle='@'+me.username;
    identity.append(button(handle,()=>copy(handle),'copy','handle'));
  } else identity.append(node('p',t('Имя пользователя не задано','No username set')));

  const info=node('div','','account-data');
  function detail(symbol,label,value,action,endIcon="copy") {
    const item=node(action?'button':'div','','datum');
    item.append(icon(symbol),node('span',label),node('b',value));
    if (action) {
      item.onclick=action;
      item.lastChild.append(icon(endIcon));
    }
    info.append(item);
  }
  const id=String(me.telegram_id);
  const locale=en?'en-GB':'ru';
  const date=new Intl.DateTimeFormat(locale,{day:'numeric',month:'short',year:'numeric'});
  const time=new Intl.DateTimeFormat(locale,{dateStyle:'short',timeStyle:'short'});
  detail('hash','Telegram ID',id,()=>copy(id));
  detail('calendar-days',t('Регистрация','Joined'),date.format(new Date(me.created_at)));
  detail('clock-3',t('Активность в боте','Last activity'),time.format(new Date(me.last_activity)));
  detail('messages-square',t('Сохранено сообщений','Saved messages'),me.message_count.toLocaleString(locale));

  detail("crown","Premium",activePlan()?.plan || t("Тарифы","Plans"),()=>go(3),"chevron-right");
  const preferences=node('div','','account-summary');
  const notifications=Number(me.notify_on_edit)+Number(me.notify_on_delete);
  for (const [symbol,label,value] of [
    ['globe',t('Язык','Language'),en?'English':'Русский'],
    ['bell-ring',t('Уведомления','Notifications'),notifications+' / 2'],
    ['hash',t('Префикс','Prefix'),me.command_prefix || '.  !']
  ]) {
    const item=node('div');
    item.append(icon(symbol),node('b',value),node('small',label));
    preferences.append(item);
  }
  const open=button(settingsTitle(),openSettings,'settings','open-settings');
  root.replaceChildren(identity,info,preferences,open);
}

function showPage() {
  const active=location.hash==='#profile';
  if (modal.open) modal.close();
  account.hidden=!active;
  $('main').hidden=active;
  $('#profile').hidden=active;
  document.title=active?profileTitle()+' · Darkvion':'Darkvion';
  if (active) {
    account.scrollTop=0;
    profileCard();
  }
  syncBack();
}

function profile() {
  if (!account.hidden) return;
  history.pushState({fromSlides:true},'','#profile');
  showPage();
}

function openSettings() {
  if (!me) return;
  const languages=node('div','','languages');
  for (const [code,name] of [['ru','Русский'],['en','English']]) {
    const option=button(name,()=>{if (code!==me.language_code) save('language_code',code);},null,'');
    option.setAttribute('aria-pressed',String((code==='en')===en));
    languages.append(option);
  }
  function toggle(label,key) {
    const item=button(label,()=>save(key,!me[key]),null,'switch');
    item.dataset.key=key;
    item.setAttribute('role','switch');
    item.setAttribute('aria-checked',me[key]);
    item.append(node('i'));
    return item;
  }
  const controls=node('div','','preferences');
  controls.append(node('h3',t('Язык бота','Bot language')),languages,
    node('h3',t('Уведомления','Notifications')),
    toggle(t('Удаление сообщений','Deleted messages'),'notify_on_delete'),
    toggle(t('Изменение сообщений','Edited messages'),'notify_on_edit'),
    commandSettings());
  sheet(settingsTitle(),controls);
}

function row(symbol,text) {
  const item=node('div','','row');
  item.append(icon(symbol),text);
  return item;
}

function connectionGuide() {
  const items=[
    row('copy',t('Скопируйте имя бота в приложении или в его профиле Telegram.',
      'Copy the bot username here or from its Telegram profile.')),
    row('settings',t('Откройте настройки профиля Telegram и выберите «Изменить».',
      'Open your Telegram profile settings and choose Edit.')),
    row('link-2',t('В «Автоматизации чатов» вставьте имя бота и нажмите «Добавить».',
      'In Chat Automation, paste the username and tap Add.')),
    row('messages-square',t('Выберите чаты и разрешите управление сообщениями.',
      'Choose chats and enable Manage Messages.')),
    node('p',privacy(),'fine')
  ];
  if (tg?.openTelegramLink) {
    items.push(button(t('Открыть через Telegram','Open via Telegram'),()=>{
      tg.openTelegramLink('https://t.me/settings/edit');
    },'arrow-up-right'));
  }
  sheet(t('Как подключить','How to connect'),...items);
}

function connect(content) {
  const handle=me?.bot_username?'@'+me.bot_username:null;
  const actions=node('div','','actions');
  if (handle) actions.append(button(handle,()=>copy(handle),'copy'));
  const settings=node('a','','action');
  settings.href='tg://settings/edit';
  settings.append(icon('settings'),t('Настройки','Settings'));
  // Keep the Mini App open when the client delegates tg:// to the system.
  settings.target='_blank';
  settings.rel='noopener noreferrer';
  settings.onclick=()=>{
    const cancel=()=>clearTimeout(fallback);
    const fallback=setTimeout(()=>{
      document.removeEventListener('visibilitychange',cancel);
      if (!document.hidden && settings.isConnected && !modal.open) connectionGuide();
    },1500);
    document.addEventListener('visibilitychange',cancel,{once:true});
  };
  actions.append(settings);
  content.append(node('p',t('Добавьте бота в «Автоматизацию чатов». С согласия участников выберите чаты для сохранения сообщений.',
    'Add the bot in Chat Automation. Select chats for message storage with the participants’ consent.')),actions,
    button(t('Инструкция и доступ к данным','Instructions and data access'),connectionGuide,'info','details'));
}

function render(direction=0) {
  document.documentElement.lang=en?'en':'ru';
  document.body.dataset.step=step;
  const slides=[
    ['send',t('Знакомство','Introduction'),t('Добро пожаловать','Welcome'),' '+t('в ','to ')],
    ['link-2',t('Подключение','Connection'),t('Подключите','Connect'),' '],
    ['pin',t('Быстрый доступ','Quick access'),t('Закрепите чат','Pin the chat')],
    ['crown',t('Возможности','Features'),'Darkvion',' Premium']
  ];
  const [symbol,label,title,suffix]=slides[step];
  const engraving=$('#engraving');
  drawIcon(engraving,symbol);
  for (const stroke of engraving.children) stroke.setAttribute('pathLength','1');
  const content=$('#copy');
  const kicker=node('div',label,'kicker');
  kicker.prepend(node('span','0'+(step+1)+' / 04'));
  const heading=node('h1',title);
  if (step===3) heading.append(node('span',suffix));
  else if (suffix) heading.append(suffix,node('span','Darkvion'));
  content.replaceChildren(kicker,heading);
  content.scrollTop=0;
  if (step===0) {
    const aboutButton=button(aboutTitle(),about,'info','');
    aboutButton.id='about';
    content.append(node('p',t('Узнавайте, когда собеседник изменяет или удаляет сообщения в Telegram.',
      'Get notified when someone edits or deletes a message in Telegram.')),aboutButton);
  } else if (step===1) connect(content);
  else if (step===2) {
    content.append(node('p',t('Закрепите Darkvion, чтобы быстрее находить уведомления и настройки.',
      'Pin Darkvion to find notifications and settings quickly.')),
      row('pin',t('В меню чата с ботом выберите «Закрепить».','Choose Pin from the bot chat menu.')));
  } else {
    showPlans(content);
  }
  $('nav').ariaLabel=t('Страницы','Pages');
  $('nav').replaceChildren(...slides.map((slide,i)=>{
    const dot=button('',()=>go(i),null,'');
    dot.ariaLabel=slide[1];
    if (i===step) dot.setAttribute('aria-current','step');
    return dot;
  }));
  $('#help span').textContent=$('#help').ariaLabel=helpTitle();
  $('#profile span').textContent=$('#profile').ariaLabel=profileTitle();
  $('#close').ariaLabel=t('Закрыть','Close');
  $('#prev').hidden=!step;
  $('#prev').ariaLabel=t('Назад','Back');
  $('#next span').textContent=step===3?t('В начало','Start over'):step?t('Далее','Next'):t('Как подключить','How to connect');
  syncBack();
  if (!reduced.matches && direction) {
    const options={duration:390,easing:'cubic-bezier(.2,.8,.2,1)'};
    content.animate([{opacity:0,transform:'translateX('+direction*35+'px)'},{opacity:1,transform:'none'}],options);
    $('.emblem').animate([
      {strokeDasharray:'0 2',opacity:0},
      {strokeDasharray:'.12 2',opacity:1,offset:.12},
      {strokeDasharray:'1 2',opacity:1}
    ],{duration:560,easing:'ease-in-out'});
  }
}

function go(index) {
  if (index===4) index=0;
  if (index<0 || index>3) return;
  if (modal.open) modal.close();
  if (!account.hidden) {
    history.replaceState(null,'',location.pathname+location.search);
    showPage();
  }
  const direction=Math.sign(index-step);
  step=index;
  if (step===3 && me) refreshPremium();
  render(direction);
  window.scrollTo(0,0);
}

function previous() {
  if (modal.open) modal.close();
  else if (!account.hidden) {
    if (history.state?.fromSlides) history.back();
    else go(step);
  } else go(step-1);
}

$('#home').onclick=()=>go(0);
$('#next').onclick=()=>go(step+1);
$('#prev').onclick=previous;
$('#help').onclick=help;
$('#profile').onclick=profile;
$('#leaveAccount').onclick=previous;
window.addEventListener('hashchange',showPage);
$('#close').onclick=()=>modal.close();
modal.onclose=()=>{notice.textContent='';syncBack();};
back?.onClick(previous);
document.onkeydown=event=>{
  if (modal.open) return;
  if (!account.hidden) {
    if (event.key==='Escape') previous();
    return;
  }
  if (event.key==='ArrowRight') go(step+1);
  if (event.key==='ArrowLeft') previous();
};
function fitViewport() {
  if (tg?.viewportHeight>0) {
    document.documentElement.style.setProperty('--app-height',tg.viewportHeight+'px');
  }
}
fitViewport();
tg?.onEvent?.('viewportChanged',fitViewport);
window.addEventListener('resize',fitViewport);

let start;
function blockPinch(event) {
  if (event.touches.length>1) {
    start=null;
    event.preventDefault();
  }
}
document.addEventListener('touchstart',blockPinch,{passive:false});
document.addEventListener('touchmove',blockPinch,{passive:false});
document.addEventListener('gesturestart',event=>event.preventDefault(),{passive:false});
document.addEventListener('dblclick',event=>event.preventDefault());
document.addEventListener('wheel',event=>{
  if (event.ctrlKey) event.preventDefault();
},{passive:false});

const main=$('main');
main.onpointerdown=event=>{
  if (event.isPrimary && event.button===0 && !event.target.closest('button,a')) {
    main.setPointerCapture(event.pointerId);
    start=event;
  }
};
main.onpointercancel=()=>{start=null;};
main.onpointerup=event=>{
  if (start?.pointerId!==event.pointerId) return;
  const dx=event.clientX-start.clientX, dy=event.clientY-start.clientY;
  start=null;
  if (Math.abs(dx)>48 && Math.abs(dx)>1.4*Math.abs(dy)) go(step-Math.sign(dx));
};

render();
tg?.ready();
tg?.expand();
if (tg?.isVersionAtLeast?.('6.9')) tg.setHeaderColor('#0f0f12');
if (tg?.initData) {
  pending=true;
  profileRequest().then(data=>{
    me=data;
    refreshPremium();
    en=me.language_code==='en';
    render();
  }).catch(error=>{errorStatus=error.message;}).finally(()=>{
    pending=false;
    if (!account.hidden) profileCard();
  });
}
showPage();
