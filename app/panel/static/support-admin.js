let supportAdminRead, supportAdminNext=null;
const supportAdminMore=document.getElementById('supportAdminMore');
supportAdminMore.onclick=()=>loadSupportAdmin(true);

function clearSupportAdmin() {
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
  summary.append(node('h3','№'+item.id),state,node('small',dates.format(new Date(item.created_at))));
  const profile=node('button','ID '+item.telegram_id,'support-author');
  profile.prepend(icon('user-round'));
  profile.append(icon('arrow-up-right'));
  profile.setAttribute('aria-label','Найти пользователя по Telegram ID '+item.telegram_id);
  profile.onclick=()=>navigate('people',String(item.telegram_id));
  const text=node('div',item.body,'support-ticket-text');
  text.dir='auto';
  const actions=node('div','','line');
  const delivery={sent:'Уведомление отправлено',pending:'Уведомление в очереди',failed:'Уведомление не доставлено'};
  actions.append(node('small',delivery[item.notification]));
  const toggle=node('button',open?'Закрыть':'Открыть снова','support-toggle');
  toggle.prepend(icon(open?'check':'refresh-cw'));
  toggle.type='button';
  toggle.onclick=async ()=>{
    toggle.disabled=true;
    try {
      await request('admin/support/'+item.id,{method:'PATCH',
        headers:{...headers,'Content-Type':'application/json'},
        body:JSON.stringify({status:open?'closed':'open'})});
      if (tab==='support') await loadSupportAdmin();
    } catch (error) {
      if (row.isConnected) $('#supportAdminStatus').textContent=error.message;
    } finally {toggle.disabled=false;}
  };
  actions.append(toggle);
  row.append(summary,profile,text,actions);
  return row;
}

async function loadSupportAdmin(append=false) {
  if (append && !supportAdminNext) return;
  if (!append) clearSupportAdmin();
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
