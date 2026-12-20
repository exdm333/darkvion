// Logical display sizes overlap across generations and change with Display Zoom.
function possibleIphones(visit) {
  if (!visit.device?.startsWith('iPhone') || !visit.screen) return;
  const size=visit.screen.split('x').map(Number).sort((a,b)=>a-b).join('x');
  const models={
    '375x667@2':'6 / 6s / 7 / 8 / SE 2–3',
    '375x812@3':'X / XS / 11 Pro / 12 mini / 13 mini',
    '414x896@2':'XR / 11',
    '414x896@3':'XS Max / 11 Pro Max',
    '390x844@3':'12 / 12 Pro / 13 / 13 Pro / 14 / 16e',
    '428x926@3':'12 Pro Max / 13 Pro Max / 14 Plus',
    '393x852@3':'14 Pro / 15 / 15 Pro / 16',
    '430x932@3':'14 Pro Max / 15 Plus / 15 Pro Max / 16 Plus',
    '402x874@3':'16 Pro / 17 / 17 Pro',
    '440x956@3':'16 Pro Max / 17 Pro Max'
  };
  const names=models[size+'@'+visit.scale];
  return names?'iPhone '+names:null;
}

function profileCards(root,user) {
  const path='users/'+user.telegram_id+'/';
  const date=value=>value?dates.format(new Date(value)):null;
  const flag=value=>value==null?null:value?'Да':'Нет';
  const role=user.owner?roles.owner:roles[user.role];
  const tiles=node('div','','person-metrics');
  function metric(label,value) {
    const tile=node('div'), number=node('b',value);
    tile.append(number,node('span',label));
    tiles.append(tile);
    return number;
  }
  metric('Сообщения',fmt(user.stored));
  const peers=metric('Диалоги','…');
  const plan=metric('Darkvion','…');
  root.append(tiles);

  function card(symbol,title,initial,open=false) {
    const box=node('div','','person-card');
    const head=node('button'), caption=node('span'), hint=node('small',initial);
    caption.append(node('strong',title),hint);
    head.append(icon(symbol),caption,icon('chevron-right'));
    const fold=node('div','','person-fold'), rows=node('div');
    fold.append(rows);
    box.append(head,fold);
    box.style.animationDelay=Math.min(root.children.length*42,300)+'ms';
    root.append(box);
    function toggle(show) {
      head.setAttribute('aria-expanded',String(show));
      fold.inert=!show;
      fold.setAttribute('aria-hidden',String(!show));
      box.classList.toggle('expanded',show);
    }
    head.onclick=()=>toggle(!box.classList.contains('expanded'));
    toggle(open);
    return (summary,fields=[])=>{
      hint.textContent=summary;
      rows.replaceChildren();
      for (const [label,value] of fields) {
        const row=node('footer',label);
        row.append(node('span',value??'—'));
        rows.append(row);
      }
      head.disabled=!fields.length;
      if (!fields.length) toggle(false);
    };
  }

  const account=card('user-round','Профиль','',true);
  const automation=card('link-2','Автоматизация чатов','Загрузка…',true);
  const telegram=card('send','Telegram','Загрузка…');
  const device=card('expand','Устройство','Загрузка…');
  const network=card('globe','Сеть и география','Загрузка…');
  const activity=card('activity','Активность','');
  const messages=card('messages-square','Переписка','Загрузка…');
  const premium=card('crown','Darkvion Premium','Загрузка…');
  const options=card('settings','Команды и уведомления','');
  account(role+' · '+(user.is_blocked?'Заблокирован':'Без ограничений'),[
    ['Telegram ID',user.telegram_id],['Имя',user.first_name],['Фамилия',user.last_name],
    ['Username',user.username?'@'+user.username:null],['Язык бота',user.language_code]
  ]);
  activity('В боте с '+date(user.created_at),[
    ['Регистрация',date(user.created_at)],['Активность в боте',date(user.last_activity)],
    ['Обновление записи',date(user.updated_at)]
  ]);
  const settingsRows=[
    ['Уведомлять о правках',flag(user.notify_on_edit)],['Уведомлять об удалениях',flag(user.notify_on_delete)]
  ];
  options('Настройки бота',settingsRows);
  const unavailable='Данные временно недоступны';
  function noVisit(reason) {
    for (const update of [telegram,device,network]) update(reason);
  }
  request(path+'visit').then(v=>{
    if (!v) return noVisit('Нет входов за последние 30 дней');
    const client={tdesktop:'Desktop',android:'Android',android_x:'Android X',macos:'macOS',ios:'iOS',
      web:'Web',weba:'Web A',webk:'Web K',unigram:'Unigram'}[v.platform];
    telegram('Вход в WebApp · '+date(v.at),[
      ['Последний вход',date(v.at)],['Авторизация Telegram',date(v.auth_date)],
      ['Клиент',client],['Версия WebApp API',v.api],['Язык Telegram',v.telegram_language],
      ['Telegram Premium',flag(v.telegram_premium)],['Бот может писать в ЛС',flag(v.allows_write)],
      ['В меню вложений',flag(v.attachment_menu)],['Тема',({dark:'Тёмная',light:'Светлая'})[v.theme]]
    ]);
    const models=possibleIphones(v);
    device(v.device||client||'Параметры экрана',[
      ['Устройство / ОС',v.device],...(models?[['Возможные модели по экрану',models]]:[]),
      ['Экран (CSS px)',v.screen?.replace('x',' × ')],['Плотность пикселей',v.scale?'×'+v.scale:null],
      ['Сенсорный ввод',flag(v.touch?v.touch==='yes':null)],['Язык WebView',v.locale],
      ['Часовой пояс',v.timezone]
    ]);
    network(v.location||v.ip||'Публичный IP недоступен',[
      [v.ip?.includes(':')?'IPv6':v.ip?'IPv4':'IP',v.ip],['Примерно по IP',v.location],
      ['Примерные координаты',v.coordinates],['Провайдер',v.isp],['Организация',v.organization],
      ['Автономная система',v.asn],['Часовой пояс IP',v.ip_timezone]
    ]);
  }).catch(()=>noVisit(unavailable));

  request(path+'summary').then(data=>{
    const when=value=>value?new Date(value).toLocaleString('ru',{
      timeZone:'UTC',dateStyle:'short',timeStyle:'medium'
    })+' UTC':null;
    const state=bot=>!bot?'Нет данных':bot.enabled?'Подключён':'Отключён';
    const connections=data.automation||[];
    const primary=connections.find(bot=>bot.main);
    const rows=[];
    if (!primary && connections.length) rows.push(['Основной бот','Нет данных']);
    for (const bot of connections) {
      rows.push([bot.main?'Основной бот':bot.username?'@'+bot.username:'Бот '+bot.bot_id,state(bot)],
        ['Подключение',when(bot.connected_at)],
        ['Отключение (получено)',when(bot.disconnected_at)]);
    }
    automation('Основной бот · '+state(primary),rows);
    peers.textContent=fmt(data.peers);
    const active=data.plans.find(item=>item.active);
    plan.textContent=active?.name||'Базовый';
    messages(fmt(data.sent)+' отправлено · '+fmt(data.received)+' получено',[
      ['Диалогов',fmt(data.peers)],['Отправлено',fmt(data.sent)],['Получено',fmt(data.received)],
      ['Первое в базе',date(data.first)],['Последнее в базе',date(data.last)],
      ...data.types.map(([name,count])=>[name,fmt(count)])
    ]);
    premium(active?active.name+' до '+date(active.end):'Нет активной подписки',[
      ['Текущий тариф',plan.textContent],
      ...data.plans.map(item=>[item.name+(item.active?' · активен':' · в очереди'),date(item.start)+' — '+date(item.end)]),
      ['Оплачено в Stars',fmt(data.totals.XTR||0)],['Оплачено в USDT',fmt(data.totals.USDT||0)],
      ...Object.entries(data.totals).filter(([asset])=>!['XTR','USDT','PROMO'].includes(asset))
        .map(([asset,sum])=>['Оплачено в '+asset,sum.toLocaleString('ru',{maximumFractionDigits:8})])
    ]);
    options('Префикс · '+(data.prefix||'. и !'),[
      ['ID в Darkvion',data.id],['Префикс',data.prefix||'. и !'],
      ['Режимы текста',data.modes.join(', ')||'Выключены'],...settingsRows,
      ['Уведомления о правках',fmt(data.events.edited||0)],['Об удалениях',fmt(data.events.deleted||0)],
      ['Исчезающие медиа',fmt(data.events.saved||0)]
    ]);
  }).catch(()=>{
    peers.textContent=plan.textContent='—';
    automation(unavailable);
    messages(unavailable);
    premium(unavailable);
  });
}
