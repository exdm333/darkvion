const plans=JSON.parse(document.getElementById('plans').textContent);
const subscriptionsPage=document.getElementById('subscriptions');
let periods=[], paying=false, starsMethod, plansOpenedAt;

function openPlans() {
  history.pushState({fromSlides:true},'','#premium');
  showPage();
}

function renderSubscriptions(resetPromo=false) {
  if (subscriptionsPage.hidden) return;
  if (resetPromo && me) $('#planPromo').replaceChildren(promoField());
  const current=activePlan();
  const timeline=$('#myPeriods');
  timeline.replaceChildren();
  for (const period of periods) {
    if (Date.parse(period.end)<=Date.now()) continue;
    const active=period===current;
    const row=node('div','',active?'plan-period active':'plan-period');
    const info=node('div');
    info.append(node('b',period.plan+' · '+(active?ui.current:ui.scheduled)),
      node('small',dateLabel(period.start)+' — '+dateLabel(period.end)));
    row.append(icon(active?'crown':'clock-3'),info);
    if (active) row.append(button(ui.report,showReport,'chart-no-axes-combined','report-link'));
    timeline.append(row);
  }
  const options=$('#planOptions');
  options.replaceChildren();
  showPlans(options);
  // Keep the entrance timeline when prices or periods arrive mid-transition.
  const elapsed=performance.now()-plansOpenedAt;
  if (!reduced.matches && elapsed<660) {
    options.querySelectorAll('.tier').forEach((card,i)=>{
      card.animate([{opacity:0,transform:'translateY(17px)'},{opacity:1,transform:'none'}],
        {duration:480,delay:i*90-elapsed,easing:'cubic-bezier(.2,.8,.2,1)',fill:'backwards'});
    });
  }
}

async function refreshPrices() {
  try {
    const response=await fetch('/api/stars',{cache:'no-store'});
    if (!response.ok) throw Error();
    const method=await response.json();
    for (const [name,plan] of Object.entries(plans)) {
      plan.stars=method.prices[name];
      plan.rub=method.rub[name];
    }
    starsMethod=method;
  } catch {
    starsMethod={enabled:false};
  }
  renderSubscriptions();
}

document.addEventListener('DOMContentLoaded',refreshPrices);

function activePlan() {
  return periods.find(p=>Date.parse(p.start)<=Date.now() && Date.parse(p.end)>Date.now());
}

function dateLabel(date) {
  return new Date(date).toLocaleDateString(en?'en-GB':'ru',{day:'numeric',month:'short',year:'numeric'});
}

async function premiumRequest(path='',method='GET') {
  if (!tg?.initData) throw new Error('401');
  const headers=appHeaders();
  if (method==='POST' && discount) headers['X-Promo-Code']=discount.code;
  if (method==='POST') headers['X-Expected-Amount']=String(adjusted(plans[path.slice(1)].stars));
  const response=await fetch('/api/me/premium'+path,{method,headers});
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
        renderSubscriptions();
      }
      if (!afterPayment) return;
      if (periods.length>count) return toast(ui.confirmed);
      await new Promise(resolve=>setTimeout(resolve,1300));
    }
    toast(ui.processing);
  } catch (error) {
    if (afterPayment || !subscriptionsPage.hidden) toast(problem(error.message));
  }
}

function benefits(name) {
  const perks=[ui.history[name],ui.total,ui.average,ui.peak,ui.activeDays];
  if (name!=='Plus') perks.push(ui.exportCsv);
  if (name==='Ultra') perks.push(ui.hourly);
  return perks;
}

function perkList(name) {
  const list=node('ul','','perk-list');
  for (const text of benefits(name)) {
    const item=node('li',text);
    item.prepend(icon('check'));
    list.append(item);
  }
  return list;
}

function adjusted(amount) {
  return discount?Math.max(1,Math.round(amount*(100-discount.percent)/100)):amount;
}

function showPlans(content) {
  if (mirrorId && me?.main_bot) {
    const link=node('a',ui.mainOnly+' · @'+me.main_bot,'open-settings');
    link.href='https://t.me/'+me.main_bot;
    content.append(link);
  }
  const browser=browserStore();
  const active=activePlan();
  const list=node('div','','plans');
  for (const [name,plan] of Object.entries(plans)) {
    const card=node('article','','tier '+name);
    const title=node('h2',name);
    card.append(tierArt(name));
    card.classList.toggle('current',active?.plan===name);
    if (active?.plan===name) title.append(node('small',ui.current));
    const price=node('div','','price');
    price.append(node('strong','≈ '+adjusted(plan.rub)+' ₽'),node('span',ui.period));
    const stars=node('div',adjusted(plan.stars)+' Telegram Stars','stars');
    stars.prepend(star());
    const choose=button((active?.plan===name?ui.extend:ui.choose)+' '+name,
      ()=>checkoutSheet(name),null,'buy');
    choose.append(icon('arrow-right'));
    card.append(title);
    const canBuy=!mirrorId && starsMethod?.enabled;
    if (browser && catalogue) {
      price.firstChild.textContent=storeAmount(name)+' '+asset;
      price.classList.add('crypto-price');
      card.append(price);
      choose.onclick=()=>selectStorePlan(name);
      choose.setAttribute('aria-pressed',String(selected===name));
    } else if (canBuy && !browser) card.append(price,stars);
    card.append(perkList(name));
    if (browser?catalogue:canBuy) card.append(choose);
    list.append(card);
  }
  if (browser) {
    if (catalogue) content.append(node('p',ui.storeTerm+' '+catalogue.method.description,'term'));
    content.append(list);
    return;
  }
  content.append(node('p',mirrorId?ui.mirrorPrivacy:starsMethod?.enabled?ui.priceHint:starsMethod?ui.paymentOff:ui.loading,'term'),list);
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
  const heading=node('div','','payment-summary');
  const price=node('strong',adjusted(plans[name].stars)+' Telegram Stars');
  price.prepend(star());
  const info=node('div');
  info.append(price,node('small','≈ '+adjusted(plans[name].rub)+' ₽ · '+ui.period));
  heading.append(info,tierArt(name));
  const details=[];
  const pay=button(ui.pay+" "+adjusted(plans[name].stars)+' Telegram Stars',()=>buy(name,pay),null,'buy');
  pay.prepend(star());
  if (starsMethod.name!=='Telegram Stars') details.push(node('h3',starsMethod.name));
  if (starsMethod.description) details.push(node('p',starsMethod.description,'fine'));
  const last=periods[periods.length-1];
  sheet('Darkvion '+name,heading,perkList(name),...details,
    node('p',ui.duration+" "+
      (last?ui.starts+" "+dateLabel(last.end):
        ui.activation),'fine'),
    pay,button(ui.support,openSupport,'message-circle'));
}

async function buy(name,pay) {
  if (paying) return;
  if (!tg?.initData || !tg.openInvoice || !tg.isVersionAtLeast?.('6.1')) {
    return toast(ui.updateTelegram);
  }
  paying=pay.disabled=true;
  try {
    const invoice=await premiumRequest('/'+name,'POST');
    if (!modal.open || !pay.isConnected) return;
    const status=await new Promise(resolve=>tg.openInvoice(invoice.url,resolve));
    if (status==='paid' || status==='pending') {
      discount=null;
      promoDraft=promoMessage='';
      renderSubscriptions(true);
      modal.close();
      toast(ui.verifying);
      await refreshPremium(true);
    } else if (status==='failed') toast(ui.failed);
  } catch (error) {
    if (error.message==='422') {
      modal.close();
      discount=null;
      promoMessage=ui.promoError;
      renderSubscriptions(true);
    } else if (error.message==='409') {
      modal.close();
      await refreshPrices();
      toast(ui.priceChanged);
    } else toast(problem(error.message));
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
    const blocks=[node('p',ui.history[plan]+' · UTC')];
    const total=rows.reduce((sum,[,n])=>sum+n,0);
    const peak=rows.reduce((best,row)=>row[1]>best[1]?row:best);
    const summary=node('div','','report-summary');
    for (const [label,value] of [
      [ui.total,total],[ui.average,(total/days).toLocaleString(document.documentElement.lang,{maximumFractionDigits:2})],
      [ui.peak,total?peak[0]+' · '+peak[1]:'—'],[ui.activeDays,rows.filter(([,n])=>n).length+' / '+days]
    ]) {
      const field=node('div');
      field.append(node('small',label),node('b',String(value)));
      summary.append(field);
    }
    blocks.push(summary);
    for (const period of periods.slice(1)) {
      blocks.push(row('calendar-days',period.plan+' · '+dateLabel(period.start)+' — '+dateLabel(period.end)));
    }
    if (plan!=='Plus') {
      const exports=node('div','','report-actions');
      const csv=['date,messages',...rows.map(r=>r.join(','))];
      if (hourly) csv.push('','hour_utc,messages',...hourly.map((v,i)=>i+','+v));
      const link=node('a',ui.download,'action');
      link.prepend(icon('download'));
      link.href='data:text/csv;charset=utf-8,'+encodeURIComponent(csv.join('\r\n'));
      link.download='darkvion.csv';
      exports.append(link,button(ui.copyCsv,()=>copy(csv.join('\r\n')),'copy'));
      blocks.push(exports);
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
    if (hourly) chart(ui.byHour,hourly.map((v,i)=>[i+':00',v]));
    chart(ui.byDay,rows);
    sheet('Darkvion '+plan,...blocks);
  } catch (error) { toast(problem(error.message)); }
}
