async function loadPayments(signal) {
  const root=$('#providers'), feedback=$('#paymentFeedback'), save=$('#savePayments');
  root.replaceChildren();
  feedback.textContent='';
  save.disabled=true;
  const {methods,crypto_ready}=await request('payment-methods',{signal});
  if (signal.aborted) return;
  const fields=[];
  for (const [provider,method] of Object.entries(methods)) {
    const stars=provider==='stars';
    const card=node('div','','card provider');
    const heading=node('label','','line');
    const enabled=node('input');
    enabled.type='checkbox';
    enabled.checked=method.enabled;
    enabled.onchange=()=>{method.enabled=enabled.checked;update();};
    const status=node('small');
    function update() {
      status.textContent=!method.enabled?'Отключён':!stars&&!crypto_ready?'Нет токена':'Включён';
      status.className=method.enabled&&(stars||crypto_ready)?'enabled':'';
    }
    update();
    heading.append(icon(stars?'star':'credit-card'),node('h3',stars?'Telegram Stars':'CryptoBot'),status,enabled);
    card.append(heading,node('small',stars?'Внутри Telegram · цены в Stars и ориентир в рублях':
      'В браузере на /app и /premium · Базовые цены в USDT, пересчёт по курсу Crypto Pay'));
    function field(parent,title,object,key,limit) {
      const label=node('label',title,'option-field');
      const input=node('input');
      input.value=object[key];
      const numeric=typeof object[key]==='number';
      if (numeric) {
        input.type='number';
        input.min=1;
        input.max=limit;
        input.step=1;
        input.inputMode='numeric';
      } else input.maxLength=limit;
      input.required=key!=='description';
      input.oninput=()=>{
        object[key]=numeric?input.valueAsNumber:input.value;
        input.setCustomValidity(key==='name'&&!input.value.trim()?'Введите название':'');
        feedback.textContent='';
      };
      fields.push(input);
      label.append(input);
      parent.append(label);
    }
    field(card,'Название для пользователя',method,'name',40);
    field(card,'Описание',method,'description',180);
    const prices=node('div','','method-prices');
    for (const plan of ['Plus','Pro','Ultra']) {
      const column=node('div');
      field(column,plan+' · '+(stars?'Stars':'USDT'),method.prices,plan,stars?10000:1000000);
      if (stars) field(column,plan+' · ₽',method.rub,plan,1000000);
      prices.append(column);
    }
    card.append(prices);
    root.append(card);
  }
  save.disabled=false;
  save.onclick=async()=>{
    if (fields.some(field=>!field.reportValidity())) return;
    save.disabled=root.inert=true;
    feedback.textContent='Сохранение…';
    try {
      await request('payment-methods',{method:'PUT',headers:{...headers,'Content-Type':'application/json'},
        body:JSON.stringify(methods)});
      feedback.textContent='Изменения сохранены';
    } catch (error) { feedback.textContent=error.message; }
    finally {save.disabled=root.inert=false;}
  };
}

const audiences=new Map([
  ['all','Все пользователи'],['users','Все, кроме команды'],['team','Команда проекта'],
  ['today','Регистрации сегодня'],['free','Без подписки'],['premium','Все с подпиской'],
  ['Plus','Тариф Plus'],['Pro','Тариф Pro'],['Ultra','Тариф Ultra'],['ru','Русский язык'],['en','Английский язык']
]);

let composer;
function createComposer() {
  const text=$('#letter'), image=$('#picture'), photo=$('#previewPhoto');
  const feedback=$('#letterFeedback'), confirmation=$('#confirmation');
  const buttons=[$('#testLetter'),$('#prepareLetter'),$('#sendLetter')];
  let token, photoURL, busy=false, running=false;
  function invalidate() {
    confirmation.hidden=true;
    token=null;
  }
  function controls() {
    for (const button of buttons) button.disabled=busy||running;
    $('.composer').inert=busy||running;
  }
  const group=picker($('#recipients'),'Аудитория',invalidate,audiences);
  group.select('all');
  function links() {
    return Array.from($('#links').children,row=>({
      label:row.children[0].value.trim(),url:row.children[1].value.trim()
    }));
  }
  function preview() {
    invalidate();
    feedback.textContent='';
    const area=$('#previewText');
    area.replaceChildren();
    // Only build known formatting elements. Never inject the message as HTML.
    let parent=area;
    for (const token of text.value.split(/(<\/?(?:b|i|u|s|code|pre|blockquote|tg-spoiler)>)/)) {
      if (/^<\/(b|i|u|s|code|pre|blockquote|tg-spoiler)>$/.test(token)) {
        if (parent!==area) parent=parent.parentElement;
      } else if (/^<(b|i|u|s|code|pre|blockquote|tg-spoiler)>$/.test(token)) {
        const tag=node(token.slice(1,-1));
        parent.append(tag);
        parent=tag;
      } else parent.append(token);
    }
    const length=Array.from(area.textContent.trim()).length;
    $('#letterCount').textContent=length+' / '+(image.files.length?1024:4096);
    if (!length && !image.files.length) area.textContent='Здесь появится ваше сообщение';
    const rows=links();
    $('#previewLinks').replaceChildren(...rows.map(item=>node('div',item.label||'Кнопка')));
    $('#addLink').disabled=rows.length>=6;
  }
  text.oninput=preview;
  for (const [tag,symbol,label] of [
    ['b','bold','Жирный'],['i','italic','Курсив'],['u','underline','Подчёркнутый'],
    ['s','strikethrough','Зачёркнутый'],['code','code','Моноширинный'],
    ['blockquote','message-circle','Цитата'],['tg-spoiler','circle-slash','Спойлер']
  ]) {
    const button=node('button');
    button.title=button.ariaLabel=label;
    button.append(icon(symbol));
    button.onclick=()=>{
      const start=text.selectionStart, end=text.selectionEnd;
      text.setRangeText('<'+tag+'>'+text.value.slice(start,end)+'</'+tag+'>',start,end);
      text.focus();
      text.setSelectionRange(start+tag.length+2,end+tag.length+2);
      preview();
    };
    $('#formatBar').append(button);
  }
  const attach=$('#attach');
  attach.prepend(icon('image'));
  $('#addLink').prepend(icon('plus'));
  $('#prepareLetter').prepend(icon('send'));
  attach.onclick=()=>{
    if (!image.files.length) return image.click();
    image.value='';
    image.onchange();
  };
  image.onchange=()=>{
    if (photoURL) URL.revokeObjectURL(photoURL);
    const file=image.files[0];
    const invalid=file && (file.size>8388608 || !['image/png','image/jpeg'].includes(file.type));
    if (invalid) image.value='';
    photo.hidden=!image.files.length;
    photo.removeAttribute('src');
    if (!photo.hidden) photo.src=photoURL=URL.createObjectURL(file);
    attach.replaceChildren(icon(photo.hidden?'image':'x'),photo.hidden?'Прикрепить фото':'Убрать фото');
    preview();
    if (invalid) feedback.textContent='Выберите PNG или JPEG до 8 МБ';
  };
  $('#addLink').onclick=()=>{
    const row=node('div','','link-row');
    for (const [hint,length] of [['Название',64],['https://…',1024]]) {
      const field=node('input');
      field.placeholder=field.ariaLabel=hint;
      field.maxLength=length;
      field.oninput=preview;
      row.append(field);
    }
    const remove=node('button');
    remove.ariaLabel='Удалить кнопку';
    remove.append(icon('x'));
    remove.onclick=()=>{row.remove();preview();};
    row.append(remove);
    $('#links').append(row);
    row.firstChild.focus();
    preview();
  };
  function progress(data) {
    running=['running','stopping'].includes(data.state);
    controls();
    $('#deliveryStatus').hidden=data.state==='idle';
    if (data.state==='idle') return;
    if (running) invalidate();
    const states={running:'Отправка',done:'Завершено',stopping:'Остановка…',stopped:'Остановлено',error:'Ошибка'};
    $('#jobState').textContent=states[data.state];
    const done=data.sent+data.failed;
    const percent=Math.floor(100*done/data.total);
    $('#percentage').textContent=percent+'%';
    $('.progress-track').setAttribute('aria-valuenow',percent);
    $('.progress-track div').style.width=percent+'%';
    $('#counters').textContent=audiences.get(data.group)+' · '+done+' из '+data.total+
      ' · Отправлено '+data.sent+' · Ошибок '+data.failed;
    $('#stopLetter').hidden=!running||data.state==='stopping';
  }
  async function submit(action) {
    if (busy) return;
    const body=new FormData();
    body.set('text',text.value);
    body.set('group',group.value);
    body.set('buttons',JSON.stringify(links()));
    if (image.files.length) body.set('photo',image.files[0]);
    busy=true;
    controls();
    feedback.textContent='Подождите…';
    try {
      const response=await fetch('/api/broadcast/'+action,{method:'POST',
        headers:{...headers,'X-Broadcast-Token':token||''},body:['test','prepare'].includes(action)?body:null});
      if (!response.ok) throw Error(({
        400:'Проверьте текст, парность тегов, фото и ссылки HTTPS.',
        401:'Откройте админку заново.',409:'Обновите статус и повторите подготовку.',
        413:'Слишком большой файл.',502:'Telegram отклонил тест. Проверьте вложение и разметку.'
      })[response.status] || 'Не удалось выполнить действие.');
      const data=await response.json();
      feedback.textContent='';
      invalidate();
      if (action==='prepare') {
        if (!data.total) feedback.textContent='В этой группе нет получателей.';
        else {
          token=data.token;
          $('#question').textContent=audiences.get(group.value)+' · Получателей: '+data.total+
            '. Подтвердите отправку в течение двух минут.';
          confirmation.hidden=false;
        }
      } else if (action==='test') feedback.textContent='Тест отправлен вам в Telegram.';
      else progress(data);
    } catch (error) {invalidate();feedback.textContent=error.message;}
    finally {busy=false;controls();}
  }
  for (const action of ['test','prepare','start','stop']) {
    $('#'+(action==='start'?'send':action)+'Letter').onclick=()=>submit(action);
  }
  $('#cancelLetter').onclick=invalidate;
  preview();
  return {progress,get busy(){return busy;}};
}

async function loadBroadcast(signal) {
  composer??=createComposer();
  async function poll() {
    try {
      const data=await request('broadcast',{signal});
      if (!signal.aborted && !composer.busy) composer.progress(data);
    } catch (error) {
      if (!signal.aborted) $('#letterFeedback').textContent=error.message;
    }
    if (!signal.aborted) timer=setTimeout(poll,1500);
  }
  await poll();
}

let promoPanel;
function promoEditor() {
  const form=$('#newPromo'), name=$('#promoName'), feedback=$('#promoFeedback');
  const list=$('#promoList'), search=$('#promoFilter');
  let codes=[];
  function changeKind(value) {
    const gift=value==='gift';
    $('#promoPlan').hidden=$('#giftDays').hidden=$('#giftDays input').disabled=!gift;
    $('#discountSize').hidden=$('#discountSize input').disabled=gift;
  }
  const kind=picker($('#promoKind'),'Тип',changeKind,new Map([['gift','Подарочная подписка'],['discount','Скидка на покупку']]));
  const plan=picker($('#promoPlan'),'Тариф',()=>{},new Map(['Plus','Pro','Ultra'].map(k=>[k,k])));
  form.querySelectorAll('.picker button').forEach(button=>button.type='button');
  kind.select('gift');
  plan.select('Plus');
  $('#generatePromo').onclick=()=>{
    name.value=Array.from(crypto.getRandomValues(new Uint8Array(6)),n=>n.toString(16).padStart(2,'0')).join('').toUpperCase();
  };
  function render() {
    list.replaceChildren();
    $('#promoCount').textContent=codes.length;
    for (const item of codes.filter(i=>i.code.includes(search.value.trim().toUpperCase()))) {
      const row=node('div','','promo-row');
      const title=node('button',item.code);
      title.append(icon('copy'));
      title.onclick=async()=>{
        try {await navigator.clipboard.writeText(item.code);title.textContent='Скопировано';setTimeout(render,1200);}
        catch {window.prompt('Скопируйте код',item.code);}
      };
      const switcher=node('input');
      switcher.type='checkbox';
      switcher.checked=item.enabled;
      switcher.ariaLabel='Доступность '+item.code;
      switcher.onchange=()=>write('PATCH',{code:item.code,enabled:switcher.checked});
      const heading=node('div','','line');
      heading.append(title,switcher);
      const end=new Date(item.expires);
      const state=end<=new Date()?'Истёк':!item.enabled?'Отключён':item.used+item.pending>=item.uses?'Лимит исчерпан':'Действует';
      const reward=item.percent?'Скидка '+item.percent+'%':item.plan+' · '+item.days+' дн.';
      row.append(heading,node('div',reward+' · '+state),
        node('small','Активации '+item.used+' / '+item.uses+' · В резерве '+item.pending+' · До '+dates.format(end)));
      list.append(row);
    }
    if (!list.childElementCount) list.append(node('small',codes.length?'Ничего не найдено':'Здесь появятся созданные коды'));
  }
  search.oninput=render;
  async function write(method,data) {
    form.inert=list.inert=true;
    feedback.textContent='';
    try {
      const res=await fetch('/api/promos',{method,headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify(data)});
      if (!res.ok) throw Error(res.status===409?'Код уже существует':'Не удалось сохранить. Проверьте данные и доступ.');
      codes=await res.json();
      if (method==='POST') {
        name.value=search.value='';
        feedback.textContent='Промокод создан';
      }
    } catch (e) {feedback.textContent=e.message;}
    finally {form.inert=list.inert=false;render();}
  }
  form.onsubmit=event=>{
    event.preventDefault();
    write('POST',{code:name.value,kind:kind.value,plan:plan.value,days:$('#giftDays input').valueAsNumber,
      percent:$('#discountSize input').valueAsNumber,uses:$('#promoUses').valueAsNumber,valid:$('#promoValid').valueAsNumber});
  };
  return data=>{codes=data;render();};
}

async function loadPromos(signal) {
  promoPanel??=promoEditor();
  const data=await request('promos',{signal});
  if (!signal.aborted) promoPanel(data);
}
