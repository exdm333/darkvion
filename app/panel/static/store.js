// Shared checkout for /premium and the subscriptions page in a regular browser.
let login, selected, catalogue, storeLoading=false, asset='USDT';
const storeBox=document.getElementById('cryptoCheckout');
const statusLine=document.getElementById('status');
const submitInvoice=document.getElementById('createInvoice');
const invoiceLink=document.getElementById('invoice');
const controls=document.getElementById('cryptoControls');
const standalone=document.body.hasAttribute('data-store');

function tierArt(name) {
  const shape=document.createElement('span');
  shape.className='tier-art';
  shape.setAttribute('aria-hidden','true');
  const symbol={Plus:'star',Pro:'layers',Ultra:'crown'}[name] || 'star';
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  const use=document.createElementNS(svg.namespaceURI,'use');
  use.setAttribute('href','/static/icons.svg#'+symbol);
  svg.append(use);
  shape.append(svg);
  return shape;
}

function browserStore() {
  const app=window.Telegram?.WebApp;
  return !app?.initData && (!app?.platform || app.platform==='unknown') &&
    !window.TelegramWebviewProxy && !window.external?.notify &&
    !location.hash.includes('tgWebAppData') && (standalone || !mirrorId);
}

function storeAmount(name) {
  return (discount?.quotes||catalogue.quotes)[asset][name];
}

function selectStorePlan(name) {
  if (submitInvoice.disabled || applying) return;
  selected=name;
  refreshStore();
  if (!standalone) storeBox.scrollIntoView({behavior:reduced.matches?'auto':'smooth',block:'start'});
}

function refreshStore() {
  if (!catalogue) return;
  const quotes=discount?.quotes||catalogue.quotes;
  if (!quotes[asset]) asset='USDT';
  const coins=Object.keys(quotes);
  const buttons=coins.map(coin=>{
    const item=document.createElement('button');
    item.textContent=coin;
    item.setAttribute('aria-pressed',String(coin===asset));
    item.onclick=()=>{asset=coin;refreshStore();};
    return item;
  });
  document.getElementById('currencies').replaceChildren(...buttons);
  document.getElementById('quoteHint').textContent=coins.length===1?ui.onlyUsdt:ui.quoteHint;
  if (login) document.getElementById('promo').replaceChildren(promoField(true));
  if (standalone) {
    for (const card of document.querySelectorAll('.store-plan')) {
      const plan=card.dataset.plan;
      card.querySelector('strong').textContent=storeAmount(plan)+' '+asset;
      card.setAttribute('aria-pressed',String(plan===selected));
    }
  } else renderSubscriptions();
  invoiceLink.hidden=true;
  invoiceLink.removeAttribute('href');
  submitInvoice.hidden=!login||!selected;
  if (selected) submitInvoice.textContent=ui.issue+' · '+selected+' · '+storeAmount(selected)+' '+asset;
  statusLine.textContent=login?(selected?ui.subscriber+' '+login.first_name+' · Telegram ID '+login.id:ui.selectPlan):ui.storeLogin;
}

function signedIn(user) {
  login=user;
  document.getElementById('login').hidden=true;
  refreshStore();
}

async function loadStore(force=false) {
  if (storeLoading || !browserStore() || (catalogue && !force)) return;
  storeLoading=true;
  storeBox.hidden=false;
  storeBox.inert=true;
  statusLine.textContent=ui.loading;
  try {
    const response=await fetch('/api/store',{cache:'no-store'});
    if (!response.ok) throw Error();
    catalogue=await response.json();
    const {username,plans,method}=catalogue;
    storeBox.querySelectorAll('[data-key]').forEach(el=>el.textContent=ui[el.dataset.key]);
    document.getElementById('providerName').textContent=method.name;
    if (standalone) {
      document.querySelector('[data-key="storeTerm"]').textContent=ui.storeTerm+' '+method.description;
      const options=document.getElementById('options');
      options.replaceChildren();
      for (const name of Object.keys(plans)) {
        const card=document.createElement('button');
        card.dataset.plan=name;
        card.className='store-plan';
        const label=document.createElement('span');
        label.textContent=name;
        const info=document.createElement('small');
        info.textContent=ui.history[name]+(name==='Plus'?'':' · CSV');
        label.append(info);
        card.append(tierArt(name),label,document.createElement('strong'));
        card.onclick=()=>selectStorePlan(name);
        options.append(card);
        selected??=name;
      }
    }
    controls.hidden=false;
    const widgetRoot=document.getElementById('login');
    if (!login && !widgetRoot.childElementCount) {
      const widget=document.createElement('script');
      widget.src='https://telegram.org/js/telegram-widget.js?22';
      widget.dataset.telegramLogin=username;
      widget.dataset.size='medium';
      widget.dataset.onauth='signedIn(user)';
      widget.onerror=()=>{statusLine.textContent=ui.retryLogin;};
      widgetRoot.append(widget);
    }
    refreshStore();
    if (force) statusLine.textContent=ui.quoteChanged;
  } catch {
    catalogue=null;
    controls.hidden=submitInvoice.hidden=invoiceLink.hidden=true;
    statusLine.textContent=ui.storeUnavailable;
    if (!standalone) renderSubscriptions();
  } finally {storeLoading=storeBox.inert=false;}
}

submitInvoice.onclick=async()=>{
  if (!login || !selected || applying || submitInvoice.disabled) return;
  submitInvoice.disabled=controls.inert=true;
  const name=selected, coin=asset, amount=storeAmount(name);
  try {
    const result=await fetch('/api/store/'+name,{method:'POST',
      headers:{'Content-Type':'application/json','X-Crypto-Asset':coin,'X-Expected-Amount':amount,
        ...(discount?{'X-Promo-Code':discount.code}:{})},body:JSON.stringify(login)});
    if (result.status===409) {
      if (discount) {
        const response=await fetch('/api/store/promo',{method:'POST',
          headers:{'Content-Type':'application/json','X-Promo-Code':discount.code},body:JSON.stringify(login)});
        if (!response.ok) throw Error(String(response.status));
        discount=await response.json();
      }
      await loadStore(true);
      return;
    }
    if (!result.ok) throw Error(String(result.status));
    const data=await result.json();
    invoiceLink.href=data.url;
    invoiceLink.hidden=false;
    submitInvoice.hidden=true;
    statusLine.textContent=name+' · '+amount+' '+coin+' · ID '+login.id+' · '+ui.expires;
  } catch (error) {
    statusLine.textContent=error.message==='422'?ui.promoError:error.message==='404'?ui.startBot:
      error.message==='401'?ui.retryLogin:ui.invoiceError;
  } finally {submitInvoice.disabled=controls.inert=false;}
};
if (standalone) {
  document.querySelectorAll('[data-key]').forEach(el=>el.textContent=ui[el.dataset.key]);
  if (browserStore()) loadStore();
  else {storeBox.hidden=false;statusLine.textContent=ui.storeUnavailable;}
}
