let supportAdminRead, supportAdminNext=null;
const supportAdminMore=document.getElementById('supportAdminMore');
supportAdminMore.onclick=()=>loadSupportAdmin(true);

const supportTicketParam=new URLSearchParams(location.search).get('ticket');
let supportTicket=/^[1-9][0-9]{0,9}$/.test(supportTicketParam)?supportTicketParam:null;
let ownerChat;

function showSupportTicket(id) {
  supportTicket=id;
  const url=new URL(location.href);
  if (id) {
    url.searchParams.set('view','support');
    url.searchParams.set('ticket',id);
  } else url.searchParams.delete('ticket');
  history.replaceState(null,'',url);
  loadSupportAdmin();
  window.scrollTo(0,0);
}

document.getElementById('supportBack').onclick=()=>showSupportTicket(null);

function clearSupportAdmin() {
  if (ownerChat) {
    ownerChat.stop();
    ownerChat=undefined;
    tg?.BackButton?.hide();
    $('#supportThread').hidden=true;
  }
  if (tab!=='support' && supportTicket) {
    supportTicket=null;
    const url=new URL(location.href);
    url.searchParams.delete('ticket');
    url.searchParams.delete('view');
    history.replaceState(null,'',url);
  }
  supportAdminRead?.abort();
  supportAdminNext=null;
  $('#supportAdminList').replaceChildren();
  supportAdminMore.hidden=true;
  $('#supportAdminStatus').textContent='';
}

function supportAdminRow(item) {
  const row=node('div','','card support-ticket');
  const summary=node('div','','line');
  const open=item.status==='open';
  const state=node('span',open?'Открыто':'Закрыто','support-state');
  if (open) state.classList.add('open');
  const latest=item.latest||item;
  summary.append(node('h3','№'+item.id),state,node('small',dates.format(new Date(latest.created_at))));
  const profile=node('button',(item.name?item.name+' · ':'')+'ID '+item.telegram_id,'support-author');
  profile.prepend(icon('user-round'));
  profile.append(icon('arrow-up-right'));
  profile.setAttribute('aria-label','Найти пользователя по Telegram ID '+item.telegram_id);
  profile.onclick=()=>navigate('people',String(item.telegram_id));
  const text=node('div',(latest.from_admin?'Вы: ':'')+(latest.body||'Вложение'),'support-ticket-text');
  text.dir='auto';
  const actions=node('div','','line');
  const delivery={sent:'Уведомление отправлено',pending:'Уведомление в очереди',failed:'Уведомление не доставлено'};
  actions.append(node('small',delivery[item.notification]));
  const view=node('button',open?'Открыть чат':'История','support-toggle');
  view.prepend(icon('messages-square'));
  view.onclick=()=>showSupportTicket(item.id);
  actions.append(view);
  row.append(summary,profile,text,actions);
  return row;
}

async function loadSupportAdmin(append=false) {
  if (append && !supportAdminNext) return;
  if (supportTicket && ownerChat) return ownerChat.refresh();
  if (!append) clearSupportAdmin();
  $('#supportThread').hidden=!supportTicket;
  $('#supportInbox').hidden=!!supportTicket;
  if (supportTicket) {
    tg?.BackButton?.show();
    ownerChat=supportChat($('#supportChat'),supportTicket,true);
    return;
  }
  supportAdminRead?.abort();
  supportAdminRead=new AbortController();
  const {signal}=supportAdminRead;
  const params=new URLSearchParams({status:supportAdminFilter.value});
  if (append) params.set('before',supportAdminNext);
  const status=$('#supportAdminStatus');
  const list=$('#supportAdminList');
  status.textContent='Загрузка…';
  supportAdminMore.disabled=true;
  try {
    const result=await request('admin/support?'+params,{signal});
    if (signal.aborted) return;
    list.append(...result.items.map(supportAdminRow));
    supportAdminNext=result.next;
    supportAdminMore.hidden=!supportAdminNext;
    status.textContent=list.childElementCount?'':'Обращений нет.';
  } catch (error) {
    if (!signal.aborted) status.textContent=error.message;
  } finally {if (!signal.aborted) supportAdminMore.disabled=false;}
}
