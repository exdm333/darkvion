const plans=JSON.parse(document.getElementById('plans').textContent);
let periods=[], paying=false;

function activePlan() {
  return periods.find(p=>Date.parse(p.start)<=Date.now() && Date.parse(p.end)>Date.now());
}

function dateLabel(date) {
  return new Date(date).toLocaleDateString(en?'en-GB':'ru',{day:'numeric',month:'short',year:'numeric'});
}

async function premiumRequest(path='',method='GET') {
  if (!tg?.initData) throw new Error('401');
  const response=await fetch('/api/me/premium'+path,{method,headers:{'X-Telegram-Init-Data':tg.initData}});
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

async function refreshPremium(afterPayment=false) {
  const count=periods.length;
  try {
    for (let i=0;i<(afterPayment?8:1);i++) {
      const updated=await premiumRequest();
      if (JSON.stringify(periods)!==JSON.stringify(updated)) {
        periods=updated;
        if (step===3) render();
        if (!account.hidden) profileCard();
      }
      if (!afterPayment) return;
      if (periods.length>count) return toast(t('Оплата подтверждена','Payment confirmed'));
      await new Promise(resolve=>setTimeout(resolve,1300));
    }
    toast(t('Платёж обрабатывается. Проверьте профиль позже.','Processing payment. Check your profile later.'));
  } catch (error) {
    if (afterPayment || step===3) toast(problem(error.message));
  }
}

function benefit(name) {
  const days=plans[name].days;
  return t('Статистика за '+days+' дней','Stats for '+days+' days')+
    (name==='Plus'?'':name==='Pro'?' · CSV':t(' · CSV по часам',' · Hourly CSV'));
}

function showPlans(content) {
  const active=activePlan();
  const list=node('div','','plans');
  if (active) list.append(button(active.plan+t(' до ',' until ')+dateLabel(active.end)+t(' · Отчёт',' · Report'),
    showReport,'chart-no-axes-combined','report-link'));
  Object.entries(plans).forEach(([name,plan],i)=>{
    const card=node('button','','tier '+name);
    const label=node('span');
    label.append(node('b',name),node('small',benefit(name)));
    const price=node('strong',String(plan.stars));
    price.append(star());
    card.append(icon(['layers','sparkles','crown'][i]),label,price,icon('chevron-right'));
    card.onclick=()=>checkoutSheet(name);
    list.append(card);
  });
  content.append(list,node('p',t('Цена за 30 дней · Без автопродления','Per 30 days · No automatic renewal'),'term'));
}

function star() {
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('viewBox','0 0 24 24');
  svg.setAttribute('aria-label','Telegram Stars');
  const path=document.createElementNS(svg.namespaceURI,'path');
  path.setAttribute('d','M12 2l3.1 6.4 7 1-5.1 5 1.2 7-6.2-3.3-6.2 3.3 1.2-7-5.1-5 7-1z');
  svg.append(path);
  return svg;
}

function checkoutSheet(name) {
  const perks=[row('activity',t('Сохранённые сообщения по дням за ','Saved messages by day for ')+plans[name].days+t(' дней',' days'))];
  if (name!=='Plus') perks.push(row('download',t('Выгрузка статистики в CSV','Export statistics to CSV')));
  if (name==='Ultra') perks.push(row('clock-3',t('Активность по часам в UTC','Hourly activity in UTC')));
  const pay=button(t('Оплатить ','Pay ')+plans[name].stars+' Telegram Stars',()=>buy(name,pay),null,'buy');
  pay.prepend(star());
  const last=periods[periods.length-1];
  sheet('Darkvion '+name,...perks,
    node('p',t('30 дней без автопродления. ','30 days without automatic renewal. ')+
      (last?t('Начало после текущего периода, ','Starts after existing access, ')+dateLabel(last.end):
        t('Доступ после подтверждения платежа.','Access after payment confirmation.')),'fine'),
    pay,node('p',t('Помощь с оплатой в боте — /paysupport','Payment support in the bot — /paysupport'),'fine'));
}

async function buy(name,pay) {
  if (paying) return;
  if (!tg?.initData || !tg.openInvoice || !tg.isVersionAtLeast?.('6.1')) {
    return toast(t('Откройте /app в актуальной версии Telegram','Open /app in an up-to-date Telegram client'));
  }
  paying=pay.disabled=true;
  try {
    const invoice=await premiumRequest('/'+name,'POST');
    if (!modal.open || !pay.isConnected) return;
    const status=await new Promise(resolve=>tg.openInvoice(invoice.url,resolve));
    if (status==='paid' || status==='pending') {
      modal.close();
      toast(t('Проверяем платёж…','Verifying payment…'));
      await refreshPremium(true);
    } else if (status==='failed') toast(t('Платёж не прошёл','Payment failed'));
  } catch (error) {
    toast(problem(error.message));
  } finally { paying=pay.disabled=false; }
}

async function showReport() {
  const plan=activePlan()?.plan;
  if (!plan) return refreshPremium();
  try {
    const {daily,hourly}=await premiumRequest('/report');
    const days=plans[plan].days;
    const counts=new Map(daily);
    const rows=Array.from({length:days},(_,i)=>{
      const day=new Date(Date.now()-86400000*i).toISOString().slice(0,10);
      return [day,counts.get(day)||0];
    });
    const blocks=[node('p',benefit(plan)+' · UTC')];
    for (const period of periods.slice(1)) {
      blocks.push(row('calendar-days',period.plan+' · '+dateLabel(period.start)+' — '+dateLabel(period.end)));
    }
    if (plan!=='Plus') {
      const csv=['date,messages',...rows.map(r=>r.join(','))];
      if (hourly) csv.push('','hour_utc,messages',...hourly.map((v,i)=>i+','+v));
      const link=node('a',t('Скачать CSV','Download CSV'),'action');
      link.prepend(icon('download'));
      link.href='data:text/csv;charset=utf-8,'+encodeURIComponent(csv.join('\r\n'));
      link.download='darkvion.csv';
      blocks.push(link,button(t('Скопировать CSV','Copy CSV'),()=>copy(csv.join('\r\n')),'copy'));
    }
    function chart(title,values) {
      blocks.push(node('h3',title));
      const max=Math.max(1,...values.map(r=>r[1]));
      for (const [label,n] of values) {
        const bar=node('div','','metric');
        const fill=node('i');
        fill.style.width=n/max*100+'%';
        bar.append(node('span',label),fill,node('b',String(n)));
        blocks.push(bar);
      }
    }
    if (hourly) chart(t('По часам','By hour'),hourly.map((v,i)=>[i+':00',v]));
    chart(t('По дням','By day'),rows);
    sheet('Darkvion '+plan,...blocks);
  } catch (error) { toast(problem(error.message)); }
}
