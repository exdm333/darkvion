const supportPage=document.getElementById('supportPage');
let supportRead, supportDraft='', supportKey, supportSubmitting=false;

function openSupport() {
  if (!supportPage.hidden) return;
  history.pushState({fromSlides:true},'','#support');
  showPage();
}

function clearSupport() {
  supportRead?.abort();
  supportPage.querySelector('#supportContent').replaceChildren();
}

async function supportFetch(path='',options={}) {
  const response=await fetch('/api/me/support'+path,{
    ...options,headers:{...appHeaders(),...(options.headers || {})}
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

function renderSupport() {
  clearSupport();
  document.title=ui.supportTitle+' · Darkvion';
  $('#supportTitle').textContent=ui.supportTitle;
  $('#leaveSupport').ariaLabel=ui.back;
  supportPage.scrollTop=0;
  const root=$('#supportContent');
  if (!me) {
    root.replaceChildren(node('p',ui.startBot));
    return;
  }

  const form=node('form');
  const label=node('label',ui.supportMessage);
  label.htmlFor='supportMessage';
  const count=node('span','','support-count');
  label.append(count);
  const field=node('textarea');
  field.id='supportMessage';
  field.maxLength=2000;
  field.rows=4;
  field.required=true;
  field.value=supportDraft;
  const send=button(ui.supportSend,null,'message-circle','open-settings support-submit');
  send.type='submit';
  field.disabled=supportSubmitting;
  function updateCount() {
    count.textContent=field.value.length+' / '+field.maxLength;
    send.disabled=supportSubmitting || !field.value.trim();
  }
  updateCount();
  const feedback=node('div');
  feedback.setAttribute('role','status');
  field.oninput=()=>{
    if (supportDraft.trim()!==field.value.trim()) supportKey=undefined;
    supportDraft=field.value;
    updateCount();
    feedback.textContent='';
  };
  form.append(node('p',ui.supportIntro,'support-intro'),label,field,send,feedback);
  const list=node('div','','support-list');
  const pageButton=button(ui.supportMore,null,null,'open-settings');
  pageButton.hidden=true;
  const empty=node('div');
  empty.setAttribute('aria-live','polite');
  root.replaceChildren(form,node('h3',ui.supportHistory),list,empty,pageButton);
  let next=null;

  async function load(append=false) {
    supportRead?.abort();
    supportRead=new AbortController();
    const {signal}=supportRead;
    pageButton.hidden=true;
    empty.textContent=ui.loading;
    try {
      const result=await supportFetch(append?'?before='+next:'',{signal});
      if (signal.aborted || !root.contains(list)) return;
      if (!append) list.replaceChildren();
      const formatter=new Intl.DateTimeFormat(en?'en':'ru',{dateStyle:'short',timeStyle:'short'});
      list.append(...result.items.map(item=>{
        const entry=node('div','','support-entry');
        const text=node('p',item.body);
        text.dir='auto';
        const meta=node('small','#'+item.id+' · '+formatter.format(new Date(item.created_at)));
        const open=item.status==='open';
        meta.append(node('b',open?ui.supportOpen:ui.supportClosed,open?'active':''));
        entry.append(meta,text);
        return entry;
      }));
      next=result.next;
      empty.textContent=list.childElementCount?'':ui.supportEmpty;
      pageButton.textContent=ui.supportMore;
      pageButton.onclick=()=>load(true);
      pageButton.hidden=!next;
    } catch (error) {
      if (signal.aborted || !root.contains(list)) return;
      empty.textContent=problem(error.message);
      pageButton.textContent=ui.supportRetry;
      pageButton.onclick=()=>load(append);
      pageButton.hidden=false;
    }
  }

  form.onsubmit=async event=>{
    event.preventDefault();
    const body=field.value.trim();
    if (!body || supportSubmitting) return;
    supportKey ??= crypto.randomUUID();
    send.disabled=field.disabled=supportSubmitting=true;
    feedback.textContent='';
    let sent=false;
    try {
      await supportFetch('',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({body,client_id:supportKey}),signal:AbortSignal.timeout(12000)});
      sent=true;
      supportKey=undefined;
      supportDraft=field.value='';
      feedback.textContent=ui.supportSent;
      if (root.contains(form)) await load();
    } catch (error) {
      feedback.textContent=['401','403','429','503'].includes(error.message)?problem(error.message):ui.supportError;
    } finally {
      field.disabled=supportSubmitting=false;
      updateCount();
      if (!root.contains(form) && !supportPage.hidden) {
        renderSupport();
        if (sent) toast(ui.supportSent);
      }
    }
  };
  load();
}
