const $ = selector => document.querySelector(selector);
const tg = window.Telegram?.WebApp;
const modal = $('dialog');
const back = tg?.BackButton;
const notice = $('#notice');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
let me, step=0, toastTimer, pending=false;
let en = (tg?.initDataUnsafe?.user?.language_code || navigator.language).startsWith('en');
const messages=JSON.parse($('#messages').textContent);
let ui=messages[en?'en':'ru'];
const profileTitle = () => ui.profile;
const helpTitle = () => ui.help;
const aboutTitle = () => ui.about;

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
    toast(ui.copied);
  } catch {
    const field=node('input','','manual-copy');
    field.readOnly=true;
    field.value=value;
    sheet(ui.manual,field);
    field.select();
  }
}

async function profileRequest(changes,signal) {
  const response=await fetch('/api/me',{
    signal,method:changes?'PATCH':'GET',
    headers:{
      ...appHeaders(),'Content-Type':'application/json',
      'X-WebApp-Platform':tg.platform || '',
      'X-WebApp-Screen':screen.width+'x'+screen.height,
      'X-WebApp-Scale':String(Number(window.devicePixelRatio.toFixed(3))),
      'X-WebApp-Locale':navigator.language || '',
      'X-WebApp-Theme':tg.colorScheme || '',
      'X-WebApp-Api':tg.version || '',
      'X-WebApp-Touch':navigator.maxTouchPoints>0?'yes':'no',
      'X-WebApp-Timezone':Intl.DateTimeFormat().resolvedOptions().timeZone || ''
    },
    body:changes ? JSON.stringify(changes) : undefined
  });
  if (!changes && response.status===404) {
    const data=await response.json();
    if (data.registration_required) return data;
  }
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

function problem(status) {
  if (status==='401' || status==='404') return ui.startBot;
  if (status==='429') return ui.rateLimit;
  if (status==='403') return ui.restricted;
  if (status==='503') return ui.maintenance;
  return ui.offline;
}

function syncBack() {
  if (step || modal.open || main.hidden) back?.show();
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
  sheet(aboutTitle(),node('p',ui.aboutText),
    button(ui.connectHelp,()=>go(1),'link-2'));
}

function help() {
  sheet(helpTitle(),
    button(ui.notifications,()=>openInbox(),'bell-ring'),
    button(ui.supportTitle,openSupport,'message-circle'),
    button(ui.guide,openGuide,'square-terminal'),
    button(ui.connectBot,()=>go(1),'link-2'),
    button(ui.pinChat,()=>go(2),'pin'),
    button(profileTitle(),()=>{modal.close();profile();},'user-round'),
    button(aboutTitle(),about,'info'),
    button(ui.privacyTitle,()=>sheet(ui.privacyTitle,node('p',ui.privacy)),'shield-check'),
    node('p',ui.reopen,'fine'));
}

async function save(key,value) {
  if (pending) return;
  pending=true;
  const body=$('.preferences');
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
    if (!settingsPage.hidden) {
      const toggle=body.querySelector('[data-key="'+key+'"]');
      if (toggle) toggle.setAttribute('aria-checked',me[key]);
      else if (key==='command_prefix') {
        body.querySelector('.commands').replaceWith(commandSettings());
        toast(ui.prefixSaved);
      } else {
        const draft=body.querySelector('.commands input').value;
        const scroll=settingsPage.scrollTop;
        renderSettings();
        const input=body.querySelector('.commands input');
        input.value=draft;
        input.oninput();
        settingsPage.scrollTop=scroll;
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
  const label=ui.prefix;
  const form=node('form','','field');
  const input=node('input');
  input.setAttribute('aria-label',label);
  input.autocomplete='off';
  input.placeholder='. / !';
  input.value=me.command_prefix || '';
  const special=/^[\p{P}\p{S}]$/u;
  let accepted=input.value;
  input.onbeforeinput=event=>{
    if (!event.inputType.startsWith('insert') || event.data==null) return;
    const next=input.value.slice(0,input.selectionStart)+event.data+input.value.slice(input.selectionEnd);
    if (!special.test(next)) event.preventDefault();
  };
  input.oninput=update;
  const submit=node('button',ui.save);
  const reset=button(ui.reset,()=>save('command_prefix',null),null,'');
  reset.type='button';
  reset.hidden=!me.command_prefix;
  const example=node('p','','fine');
  function update() {
    // Paste, autofill and some mobile keyboards can bypass beforeinput.
    if (!input.value || special.test(input.value)) accepted=input.value;
    else input.value=accepted;
    submit.disabled=accepted===(me.command_prefix || '');
    const prefix=input.value || '.';
    example.textContent=prefix+'calc 2+2 · '+prefix+'help -tb';
  }
  form.onsubmit=event=>{
    event.preventDefault();
    if (!submit.disabled) save('command_prefix',input.value || null);
  };
  update();
  form.append(input,reset,submit);
  block.append(settingHeading('hash',label),form,example,node('p',ui.prefixHint,'fine'));
  return block;
}

let errorStatus='401';
const account=$('#account');
const settingsPage=$('#settingsPage');
const settingsTitle=()=>ui.settings;
let avatarImage;

async function loadAvatar(placeholder) {
  try {
    const response=await fetch('/api/me/avatar',{headers:appHeaders()});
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
  $('#leaveAccount').ariaLabel=ui.back;
  if (!me) {
    const empty=node('div','','guest');
    empty.append(icon('user-round'),node('p',pending?ui.loading:problem(errorStatus)));
    root.replaceChildren(empty);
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
  } else identity.append(node('p',ui.noUsername));

  const info=node('div','','account-data');
  function detail(symbol,label,value,action) {
    const item=node(action?'button':'div','','datum');
    item.append(icon(symbol),node('span',label),node('b',value));
    if (action) {
      item.onclick=action;
      item.lastChild.append(icon('copy'));
    }
    info.append(item);
  }
  const id=String(me.telegram_id);
  const locale=en?'en-GB':'ru';
  const date=new Intl.DateTimeFormat(locale,{day:'numeric',month:'short',year:'numeric'});
  detail('hash','Telegram ID',id,()=>copy(id));
  detail('calendar-days',ui.joined,date.format(new Date(me.created_at)));
  identity.append(info);
  const links=node('div','','profile-links');
  function link(label,action,symbol) {
    const item=button(label,action,symbol,'open-settings');
    item.append(icon('chevron-right'));
    links.append(item);
  }
  link(ui.subscriptions,openPlans,'crown');
  link(ui.notifications,()=>openInbox(),'bell-ring');
  link(ui.supportTitle,openSupport,'message-circle');
  link(settingsTitle(),openSettings,'settings');
  if (!mirrorId) link(ui.mirror,openMirror,'bot');
  else links.append(node('div',ui.mirrorPrivacy,'mirror-note'));
  root.replaceChildren(identity,links);
}

function showPage() {
  if (!launch.hidden) return;
  const settings=location.hash==='#settings' && !!me;
  const active=location.hash==='#profile' || (location.hash==='#settings' && !me);
  if (modal.open) modal.close();
  account.hidden=!active;
  settingsPage.hidden=!settings;
  subscriptionsPage.hidden=location.hash!=='#premium';
  const commands=location.hash==='#commands';
  guide.hidden=!commands;
  inbox.hidden=!/^#notifications(\/\d{1,10})?$/.test(location.hash);
  supportPage.hidden=location.hash!=='#support';
  main.hidden=!subscriptionsPage.hidden || active || settings || commands || !inbox.hidden || !supportPage.hidden;
  if (supportPage.hidden) clearSupport();
  if (inbox.hidden) clearInbox();
  for (const [id,current] of Object.entries({
    navHome:!main.hidden, openGuide:commands, navInbox:!inbox.hidden,
    navPremium:!subscriptionsPage.hidden, profile:active || settings
  })) {
    const tab=document.getElementById(id);
    if (current) tab.setAttribute('aria-current','page');
    else tab.removeAttribute('aria-current');
  }
  document.title=active?profileTitle()+' · Darkvion':'Darkvion';
  if (settings) {
    settingsPage.scrollTop=0;
    renderSettings();
  }
  if (!subscriptionsPage.hidden) {
    document.title=ui.subscriptions+' · Darkvion';
    $('#subscriptionsTitle').textContent=ui.subscriptions;
    $('#leavePlans').ariaLabel=ui.back;
    $('#plansScroll').scrollTop=0;
    plansOpenedAt=performance.now();
    renderSubscriptions(true);
    if (me) refreshPremium();
    else if (browserStore()) loadStore();
  }
  if (!inbox.hidden) renderInbox();
  if (!supportPage.hidden) renderSupport();
  if (commands) {
    $('#query').value='';
    renderGuide();
  }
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
  if (!me || !settingsPage.hidden) return;
  history.pushState({fromSlides:true},'','#settings');
  showPage();
}

function settingHeading(symbol,title) {
  const heading=node('h3',title);
  heading.prepend(icon(symbol));
  return heading;
}

function renderSettings() {
  document.title=settingsTitle()+' · Darkvion';
  $('#settingsTitle').textContent=settingsTitle();
  $('#leaveSettings').ariaLabel=ui.back;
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
  const language=node('div');
  language.append(settingHeading('globe',ui.language),languages);
  const notifications=node('div');
  notifications.append(settingHeading('bell-ring',ui.notifications),
    toggle(ui.deleted,'notify_on_delete'),
    toggle(ui.edited,'notify_on_edit'));
  $('.preferences').replaceChildren(language,notifications,commandSettings());
}

function row(symbol,text) {
  const item=node('div','','row');
  item.append(icon(symbol),text);
  return item;
}

function connectionGuide() {
  const items=[
    row('copy',ui.copyBot),
    row('settings',ui.editTelegram),
    row('link-2',ui.automation),
    row('messages-square',ui.chooseChats)
  ];
  sheet(ui.connectHelp,...items);
}

function connect(content) {
  if (mirrorId) content.append(node('div',ui.mirrorPrivacy,'mirror-note'));
  const handle=me?.bot_username?'@'+me.bot_username:null;
  const actions=node('div','','actions');
  if (handle) actions.append(button(handle,()=>copy(handle),'copy'));
  const settings=node('a','','action');
  settings.href='tg://settings/edit';
  settings.append(icon('settings'),ui.settings);
  actions.append(settings);
  content.append(node('p',ui.connectionText),actions,
    button(ui.instructions,connectionGuide,'info','details'));
}

function render(direction=0) {
  document.documentElement.lang=en?'en':'ru';
  ui=messages[document.documentElement.lang];
  // The text length differs by slide and locale. Ease the illustration and controls
  // from their previous positions when the layout changes.
  const moving=direction && !reduced.matches ? document.querySelectorAll('.scene,main footer,main nav') : [];
  const previousTop=Array.from(moving,element=>element.getBoundingClientRect().top);
  const slides=[
    [ui.intro,ui.welcome,ui.to+' '],
    [ui.connection,ui.connect,''],
    [ui.quick,ui.pinChat],
    [ui.features,'Darkvion','Premium']
  ];
  const [label,title,suffix]=slides[step];
  document.querySelectorAll('.shield').forEach((image,i)=>image.classList.toggle('active',i===step));
  const content=$('#copy');
  content.dataset.step=step;
  const kicker=node('div',label,'kicker');
  kicker.prepend(node('span','0'+(step+1)+' / 04'));
  const heading=node('h1',title);
  if (suffix!=null) {
    const line=node('span',step===3?'':suffix,'brand-line');
    line.append(node('em',step===3?suffix:'Darkvion'));
    heading.append(' ',line);
  }
  content.replaceChildren(kicker,heading);
  content.scrollTop=0;
  if (step===0) {
    content.append(node('p',ui.introText));
  } else if (step===1) connect(content);
  else if (step===2) {
    content.append(node('p',ui.pinText),
      row('pin',ui.pinHint));
  } else {
    content.append(node('p',ui.premiumIntro),button(ui.viewPlans,openPlans,'crown','open-settings view-plans'));
  }
  const nav=$('nav');
  nav.ariaLabel=ui.pages;
  // Keep the same track and targets across renders, including quick swipes.
  if (!nav.childElementCount) {
    slides.forEach((_,i)=>nav.append(button('',()=>go(i),null,'')));
  }
  nav.style.setProperty('--step',step);
  slides.forEach((slide,i)=>{
    const dot=nav.children[i];
    dot.ariaLabel=slide[0];
    if (i===step) dot.setAttribute('aria-current','step');
    else dot.removeAttribute('aria-current');
  });
  $('#destinations').ariaLabel=ui.pages;
  $('#navHome span').textContent=ui.home;
  $('#navInbox span').textContent=ui.notifications;
  $('#about span').textContent=ui.about;
  $('#about').hidden=step!==0;
  $('#openGuide span').textContent=$('#openGuide').ariaLabel=ui.guide;
  $('#help span').textContent=$('#help').ariaLabel=helpTitle();
  $('#profile span').textContent=$('#profile').ariaLabel=profileTitle();
  $('#close').ariaLabel=ui.close;
  $('#prev').hidden=!step;
  $('#prev').ariaLabel=ui.back;
  $('#next span').textContent=step===3?ui.restart:step?ui.next:ui.connectHelp;
  syncBack();
  if (!reduced.matches && direction) {
    const options={duration:390,easing:'cubic-bezier(.2,.8,.2,1)'};
    content.animate([{opacity:0,transform:'translateX('+direction*35+'px)'},{opacity:1,transform:'none'}],options);
    moving.forEach((element,i)=>{
      const offset=previousTop[i]-element.getBoundingClientRect().top;
      const tilt=element.classList.contains('scene')?' perspective(850px) rotateY('+direction*14+'deg) scale(.93)':'';
      element.animate([{transform:'translateY('+offset+'px)'+tilt},{transform:'none'}],
        {...options,duration:tilt?620:390});
    });
  }
}

function go(index) {
  if (index===4) index=0;
  if (index<0 || index>3) return;
  if (modal.open) modal.close();
  if (main.hidden) {
    history.replaceState(null,'',location.pathname+location.search);
    showPage();
  }
  const direction=Math.sign(index-step);
  step=index;
  render(direction);
  window.scrollTo(0,0);
}

function previous() {
  if (modal.open) modal.close();
  else if (main.hidden) {
    if (history.state?.fromSlides) history.back();
    else if (!settingsPage.hidden) {
      history.replaceState(null,'','#profile');
      showPage();
    } else if (!inbox.hidden && location.hash.includes('/')) {
      history.replaceState(null,'','#notifications');
      showPage();
    } else go(step);
  } else go(step-1);
}

$('#home').onclick=()=>go(0);
$('#next').onclick=()=>go(step+1);
$('#prev').onclick=previous;
$('#about').onclick=about;
$('#navHome').onclick=()=>go(0);
$('#openGuide').onclick=()=>{if (guide.hidden) openGuide();};
$('#navInbox').onclick=()=>{if (location.hash!=='#notifications') openInbox();};
$('#navPremium').onclick=()=>{if (subscriptionsPage.hidden) openPlans();};
$('#leaveGuide').onclick=previous;
$('#leaveInbox').onclick=previous;
$('#leaveSupport').onclick=previous;
$('#help').onclick=help;
$('#profile').onclick=profile;
$('#leaveAccount').onclick=previous;
$('#leaveSettings').onclick=previous;
$('#leavePlans').onclick=previous;
window.addEventListener('hashchange',showPage);
$('#close').onclick=()=>modal.close();
modal.onclose=()=>{notice.textContent='';syncBack();};
back?.onClick(previous);
document.onkeydown=event=>{
  if (pending || !launch.hidden || modal.open) return;
  if (main.hidden) {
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

// The launch parameter controls navigation only. /api/me checks signed initData.
const launch=$('#launch');
const params=new URLSearchParams(location.search);
const startParam=tg?.initDataUnsafe?.start_param || params.get('tgWebAppStartParam');
const appPath=location.pathname+(mirrorId?'?mirror='+encodeURIComponent(mirrorId):'');
const destination=startParam==='commands'?'commands':params.get('view');
if (['profile','commands','settings','premium','support'].includes(destination) || /^notifications(\/\d{1,10})?$/.test(destination)) {
  history.replaceState(null,'',appPath+'#'+destination);
} else if (['connect','pin'].includes(destination)) {
  step=['','connect','pin'].indexOf(destination);
  history.replaceState(null,'',appPath);
}
render();
tg?.ready();
tg?.expand();
if (tg?.isVersionAtLeast?.('6.9')) tg.setHeaderColor?.('#0e0e12');
if (tg?.isVersionAtLeast?.('6.1')) tg.setBackgroundColor?.('#0e0e12');
if (tg?.isVersionAtLeast?.('7.10')) tg.setBottomBarColor?.('#0e0e12');
const splash=$('#splash');
const progress=$('.splash-track i');

const percentage=$('.splash-meta b');

function fillProgress(from,to,duration) {
  const started=performance.now();
  return new Promise(resolve=>{
    function frame(now) {
      const t=reduced.matches?1:Math.max(0,Math.min(1,(now-started)/duration));
      const value=t===1?to:from+(to-from)*(1-(1-t)**2);
      progress.style.transform='scaleX('+value+')';
      percentage.textContent=Math.floor(100*value)+'%';
      if (t===1) resolve();
      else requestAnimationFrame(frame);
    }
    frame(started);
  });
}

async function finishLaunch() {
  const page=[launch,account,settingsPage,subscriptionsPage,guide,inbox,supportPage,main].find(element=>!element.hidden);
  const mark=$('.splash-mark');
  const start=mark.getBoundingClientRect();
  const destinationMark=page===main?$('.crest'):page===launch?$('.launch-mark'):null;
  const target=destinationMark?.getBoundingClientRect();
  splash.classList.add('finished');
  splash.setAttribute('aria-hidden','true');
  if (!reduced.matches) {
    const options={duration:600,easing:'cubic-bezier(.36,0,.12,1)'};
    // Carry the engraved shield into the slide instead of flashing a second copy.
    let end='translateY(-18px) scale(.8)';
    if (target) {
      const x=target.left-start.left+(target.width-start.width)/2;
      const y=target.top-start.top+(target.height-start.height)/2;
      end='translate('+x+'px,'+y+'px) scale('+target.width/start.width+')';
      (page===main?$('.crest'):destinationMark).animate([{opacity:0},{opacity:0,offset:.46},{opacity:1}],options);
    }
    mark.animate([{transform:'none'},{transform:end}],options);
    await page.animate([
      {opacity:0,transform:target?'none':'translateY(14px) scale(.98)'},
      {opacity:1,transform:'none'}
    ],options).finished;
  }
  $('header').inert=main.inert=launch.inert=false;
  pending=false;
}

function launchMessage(title,text,username) {
  const shield=new Image();
  shield.alt='';
  shield.src='/static/shield-'+(username?'user-round-plus':'circle-slash')+'.webp';
  $('.launch-mark').replaceChildren(shield);
  launch.hidden=false;
  $('header').hidden=main.hidden=true;
  back?.hide();
  $('#launch h2').textContent=title;
  $('#launch p').textContent=text;
  const actions=$('#launchActions');
  actions.replaceChildren();
  if (username && /^[A-Za-z0-9_]+$/.test(username)) {
    const link=node('a',ui.registerBot,'open-settings');
    link.prepend(icon('send'));
    link.href='https://t.me/'+username+'?start=commands';
    if (tg?.openTelegramLink) link.onclick=event=>{
      event.preventDefault();
      tg.openTelegramLink(link.href);
      tg.close();
    };
    actions.append(link);
  }
  actions.append(button(ui.recheck,checkRegistration,'refresh-cw'));
  return finishLaunch();
}

async function checkRegistration() {
  pending=true;
  $('header').inert=main.inert=launch.inert=true;
  splash.classList.remove('finished');
  splash.ariaLabel=ui.loading;
  $('.splash-meta span').textContent=ui.loading;
  splash.removeAttribute('aria-hidden');
  // The last segment waits for both the opening animation and Telegram authentication.
  const opening=fillProgress(0,.88,1250);
  let data;
  const controller=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),12000);
  try {
    if (tg?.initData) data=await profileRequest(null,controller.signal);
  } catch (error) {
    errorStatus=error.message;
  } finally {
    clearTimeout(timeout);
  }
  await opening;
  await fillProgress(.88,1,340);
  if (!reduced.matches) await new Promise(resolve=>setTimeout(resolve,130));
  if (!tg?.initData) {
    if (startParam==='commands') return launchMessage('Darkvion',ui.startBot);
    showPage();
    return finishLaunch();
  }
  if (!data) return launchMessage('Darkvion',problem(errorStatus));
  if (data.registration_required) {
    if (!data.bot_username) return launchMessage('Darkvion',ui.offline);
    return launchMessage(ui.registerTitle,ui.registerText,data.bot_username);
  }
  me=data;
  en=me.language_code==='en';
  launch.hidden=true;
  $('header').hidden=false;
  render();
  showPage();
  await finishLaunch();
}

checkRegistration();
