const supportPage=document.getElementById('supportPage');
let userChat, supportRead, supportDraft='', supportKey, supportSubmitting=false;

function openSupport() {
  if (!supportPage.hidden) return;
  history.pushState({fromSlides:true},'','#support');
  showPage();
}

function openTicket(id) {
  history.pushState({fromSlides:true},'','#support/'+id);
  showPage();
}

function clearSupport() {
  userChat?.stop();
  userChat=undefined;
  supportPage.classList.remove('in-chat');
  supportRead?.abort();
  supportPage.querySelector('#supportContent').replaceChildren();
}

async function supportFetch(path='',options={}) {
  const response=await fetch('/api/me/support'+path,{
    ...options,headers:{...appHeaders(),...(options.headers || {})}
  });
  if (response.status===429 && await response.text()==='storage_limit') throw Error('storage_limit');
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

  const id=location.hash.split('/')[1];
  if (id) {
    supportPage.classList.add('in-chat');
    userChat=supportChat(root,id);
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
  field.value=supportDraft;
  const send=button(ui.supportSend,null,'message-circle','open-settings support-submit');
  send.type='submit';
  field.disabled=supportSubmitting;
  const feedback=node('div');
  feedback.setAttribute('role','status');
  const picker=supportPicker(ui,feedback,()=>{supportKey=undefined;updateCount();});
  picker.attach.append(ui.supportAttach);
  picker.busy(supportSubmitting);
  function updateCount() {
    count.textContent=field.value.length+' / '+field.maxLength;
    send.disabled=supportSubmitting || (!field.value.trim() && !picker.files.length);
  }
  updateCount();
  field.oninput=()=>{
    if (supportDraft.trim()!==field.value.trim()) supportKey=undefined;
    supportDraft=field.value;
    updateCount();
    feedback.textContent='';
  };
  form.append(node('p',ui.supportIntro,'support-intro'),label,field,picker.input,
    picker.attach,node('small',ui.supportFormats+' · '+ui.supportMax,'ticket-hint'),picker.strip,send,feedback);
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
        const entry=node('button','','support-entry');
        entry.onclick=()=>openTicket(item.id);
        const last=item.latest||item;
        const text=node('span',last.body||ui.supportMedia,'support-preview');
        text.dir='auto';
        const meta=node('small','#'+item.id+' · '+formatter.format(new Date(last.created_at)));
        const open=item.status==='open';
        meta.append(node('b',open?ui.supportOpen:ui.supportClosed,open?'active':''));
        const author=last.from_admin?ui.supportTitle:ui.supportYou;
        const preview=node('span','','support-snippet');
        preview.append(node('b',author),text,icon('chevron-right'));
        entry.append(meta,preview);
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
    if ((!body && !picker.files.length) || supportSubmitting) return;
    supportKey ??= crypto.randomUUID();
    send.disabled=field.disabled=supportSubmitting=true;
    feedback.textContent='';
    picker.busy(true);
    let sent=false;
    try {
      const ticket=await supportFetch('',{method:'POST',...supportPayload(body,supportKey,picker.files),
        signal:AbortSignal.timeout(picker.files.length?120000:12000)});
      sent=true;
      supportKey=undefined;
      supportDraft=field.value='';
      picker.clear();
      feedback.textContent=ui.supportSent;
      if (root.contains(form)) openTicket(ticket.id);
    } catch (error) {
      feedback.textContent=supportFileError(ui,error.message) || (error.message==='429'?ui.supportQuota:
        ['401','403','503'].includes(error.message)?problem(error.message):ui.supportError);
    } finally {
      picker.busy(false);
      field.disabled=supportSubmitting=false;
      updateCount();
      // An upload may finish after the user opened a chat. Keep its draft and polling intact.
      if (!root.contains(form) && !supportPage.hidden && !userChat) {
        renderSupport();
        if (sent) toast(ui.supportSent);
      }
    }
  };
  load();
}
