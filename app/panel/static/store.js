document.documentElement.lang=navigator.language.startsWith('en')?'en':'ru';
const ui=JSON.parse(document.querySelector('#messages').textContent)[document.documentElement.lang];
document.querySelectorAll('[data-key]').forEach(el=>el.textContent=ui[el.dataset.key]);
const statusLine=document.querySelector('#status');
const submit=document.querySelector('.buy');
const invoice=document.querySelector('#invoice');
let login,selected,prices;
function storeAmount(name) {
  return discount?(prices[name]*(100-discount.percent)/100).toFixed(2):String(prices[name]);
}
function refreshStore() {
  document.querySelector('#promo').replaceChildren(promoField(true));
  for (const card of document.querySelectorAll('.store-plan')) {
    card.querySelector('strong').textContent=storeAmount(card.dataset.plan)+' USDT';
    if (card.dataset.plan===selected) card.click();
  }
}
function signedIn(user) {
  login=user;
  refreshStore();
  statusLine.textContent=ui.subscriber+' '+user.first_name+' · Telegram ID '+user.id;
  submit.hidden=false;
}
async function loadStore() {
  const response=await fetch('/api/store');
  if (!response.ok) throw new Error();
  const {username,plans,method}=await response.json();
  prices=method.prices;
  document.querySelector('.kicker').textContent=method.name+' · USDT';
  if (method.description) document.querySelector('[data-key="storeTerm"]').append(' '+method.description);
  statusLine.textContent=ui.storeLogin;
  for (const [name,plan] of Object.entries(plans)) {
    const card=document.createElement('button');
    card.dataset.plan=name;
    card.className='store-plan '+name;
    const label=document.createElement('span');
    label.textContent=name;
    const info=document.createElement('small');
    info.textContent=ui.history[name]+(name==='Plus'?'':' · CSV');
    label.append(info);
    const price=document.createElement('strong');
    price.textContent=plan.usdt+' USDT';
    card.append(label,price);
    card.onclick=()=>{
      document.querySelectorAll('.store-plan').forEach(el=>el.ariaPressed=String(el===card));
      selected=name;
      invoice.hidden=true;
      submit.hidden=!login;
      submit.textContent=ui.issue+' · '+name+' · '+price.textContent;
    };
    document.querySelector('#options').append(card);
    if (!selected) card.click();
  }
  const widget=document.createElement('script');
  widget.src='https://telegram.org/js/telegram-widget.js?22';
  widget.dataset.telegramLogin=username;
  widget.dataset.size='large';
  widget.dataset.onauth='signedIn(user)';
  document.querySelector('#login').append(widget);
}
submit.onclick=async()=>{
  submit.disabled=true;
  document.querySelector('#promo').inert=true;
  const name=selected;
  try {
    const result=await fetch('/api/store/'+name,{method:'POST',
      headers:{'Content-Type':'application/json','X-Expected-Amount':storeAmount(name),...(discount?{'X-Promo-Code':discount.code}:{})},body:JSON.stringify(login)});
    if (!result.ok) throw new Error(String(result.status));
    const data=await result.json();
    if (name!==selected) return;
    invoice.href=data.url;
    invoice.hidden=false;
    submit.hidden=true;
    statusLine.textContent=name+' · ID '+login.id+' · '+ui.expires;
  } catch (error) {
    statusLine.textContent=error.message==='422'?ui.promoError:error.message==='409'?ui.priceChanged:error.message==='404'?ui.startBot:
      error.message==='401'?ui.retryLogin:ui.invoiceError;
  } finally {submit.disabled=false;document.querySelector('#promo').inert=false;}
};
loadStore().catch(()=>statusLine.textContent=ui.storeUnavailable);
