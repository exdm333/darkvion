let supportAdminRead, supportAdminNext=null;
const supportAdminFilter=document.getElementById('supportFilter');
const supportAdminMore=document.getElementById('supportAdminMore');
supportAdminFilter.onchange=()=>load();
supportAdminMore.onclick=()=>loadSupportAdmin(true);

function clearSupportAdmin() {
  supportAdminRead?.abort();
  supportAdminNext=null;
  $('#supportAdminList').replaceChildren();
  supportAdminMore.hidden=true;
  $('#supportAdminStatus').textContent='';
}

function supportAdminRow(item) {
  const row=node('div','','support-ticket');
  const summary=node('div','','line');
  summary.append(node('strong','№'+item.id),node('small','Telegram ID: '+item.telegram_id),
    node('small',dates.format(new Date(item.created_at))));
  const text=node('div',item.body,'support-ticket-text');
  text.dir='auto';
  const actions=node('div','','line');
  const state=item.status==='open'?'Открыто':'Закрыто';
  const delivery={sent:'уведомление отправлено',pending:'уведомление в очереди',failed:'уведомление не доставлено'};
  actions.append(node('small',state+' · '+delivery[item.notification]));
  const toggle=node('button',item.status==='open'?'Закрыть':'Открыть снова');
  toggle.type='button';
  toggle.onclick=async ()=>{
    toggle.disabled=true;
    try {
      await request('admin/support/'+item.id,{method:'PATCH',
        headers:{...headers,'Content-Type':'application/json'},
        body:JSON.stringify({status:item.status==='open'?'closed':'open'})});
      if (tab==='support') await loadSupportAdmin();
    } catch (error) {
      if (row.isConnected) $('#supportAdminStatus').textContent=error.message;
    } finally {toggle.disabled=false;}
  };
  actions.append(toggle);
  row.append(summary,text,actions);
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
