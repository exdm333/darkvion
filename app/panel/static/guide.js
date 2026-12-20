const guide=document.getElementById('guide');

function openGuide() {
  if (guide.hidden) history.pushState({fromSlides:true},'','#commands');
  showPage();
}

function guideEntries() {
  const prefix=me?.command_prefix || '.';
  const entries=ui.commandList.map(command=>{
    const {name,description,mode,flags}=command;
    const notes=[], examples=[prefix+command.example];
    if (mode) {
      notes.push(ui.guideMode);
      if (['bold','italic','underline','monospace'].includes(name)) notes.push(ui.guideFormats);
      if (['kawaii','tsundere','yandere'].includes(name)) notes.push(ui.guideStyles);
    } else if (name==='fake') {
      notes.push(description);
      examples.splice(0,1,...['fake','fake 30','fake photo 30','fake stop'].map(text=>prefix+text));
    } else if (name==='switch') notes.push(ui.guideSwitch);
    else {
      notes.push(ui.guidePrivate);
      examples.push(examples[0]+' -tb');
    }
    for (const flag of flags) {
      notes.push(flag.short+' / '+flag.long+' · '+flag.description);
      examples.push(examples[0]+' '+flag.short);
    }
    return {name,group:mode?'modes':'tools',title:prefix+name,
      summary:name==='fake'?ui.guideFake:description,notes,examples};
  });
  for (const [name,summary] of Object.entries(ui.botCommands)) {
    entries.push({name,group:'bot',title:'/'+name,summary,notes:[ui.guideBotHint],
      examples:['/'+name]});
  }
  return entries;
}

const guideIcons={
  calc:'calculator',rand:'dices',help:'circle-help',fake:'activity',upper:'case-upper',
  bold:'bold',italic:'italic',underline:'underline',monospace:'code',leet:'hash',kawaii:'heart',
  tsundere:'sparkles',yandere:'wand-sparkles',switch:'keyboard',type:'type',start:'play',app:'layers',
  profile:'user-round',settings:'settings',prefix:'square-terminal',language:'globe',id:'hash',
  connect:'link-2',pin:'pin',premium:'crown',paysupport:'message-circle',notifications:'bell-ring'
};

function guideDemo(entry) {
  const {name,group,examples}=entry;
  const demo=node('div','','guide-demo');
  const top=node('div','','demo-top');
  const stage=node('div','','demo-stage');
  function play() {
    const input=node('div',examples[0],'demo-input');
    const result=node('div','','demo-result');
    const output=node('div','','demo-bubble');
    let label=ui.guideResult;
    if (group==='tools' && name!=='fake') {
      label=ui.guideEdited;
      result.classList.add('demo-edited');
    }
    if (group==='bot' || name==='help') {
      const page={app:'start',help:'commands',id:'profile',language:'settings',prefix:'settings'}[name] || name;
      if (group==='bot') label='Darkvion';
      output.classList.add('demo-link');
      output.append(icon(name==='paysupport'?'message-circle':'arrow-up-right'),
        name==='paysupport'?ui.guideSupport:ui.appButtons[page] || entry.summary);
    } else if (group==='modes') {
      const sample=name==='leet'?'Hello':ui.guideHello;
      label=ui.guideNext+' · '+sample;
      output.textContent=ui.modeSamples[name] || (name==='leet'?'H3ll0':sample);
      output.dataset.mode=name;
    } else if (name==='type') {
      Array.from(examples[0].slice(entry.title.length+1)).forEach((letter,i)=>{
        const character=node('span',letter);
        character.style.animationDelay=(.85+i*.24)+'s';
        output.append(character);
      });
    } else if (name==='switch') {
      input.prepend(node('small',ui.guideReply+' · '+(en?'руддщ':'Ghbdtn')));
      output.textContent=en?'hello':'Привет';
    } else if (name==='fake') {
      label=ui.guideStatus;
      output.classList.add('demo-status');
      output.append(icon('activity'),ui.guideTyping);
    } else {
      output.textContent={calc:'4',rand:String(1+Math.floor(Math.random()*100)),upper:'HELLO'}[name] || entry.summary;
    }
    result.append(node('small',label),output);
    stage.replaceChildren(input,result);
  }
  top.append(node('strong',ui.guideDemo),button(ui.guideReplay,play,'refresh-cw',''));
  demo.append(top,stage);
  play();
  return demo;
}

function guideCard(entry,stars,save) {
  const card=node('div','','guide-card');
  const head=node('div','','guide-row');
  const toggle=node('button','','guide-toggle');
  const label=node('span');
  label.append(node('code',entry.title),node('span',entry.summary));
  const mark=node('span','','guide-symbol');
  mark.append(icon(guideIcons[entry.name] || 'square-terminal'));
  toggle.append(mark,label,icon('chevron-right'));
  const star=button('',()=>{
    if (stars.has(entry.key)) stars.delete(entry.key);
    else stars.add(entry.key);
    syncStar();
    save();
  },'star','guide-star');
  function syncStar() {
    const on=stars.has(entry.key);
    star.ariaLabel=(on?ui.guideUnstar:ui.guideStar)+' '+entry.title;
    star.setAttribute('aria-pressed',String(on));
  }
  syncStar();
  head.append(toggle,star);
  card.dataset.group=entry.group;
  const details=node('div','','guide-details');
  details.inert=true;
  toggle.setAttribute('aria-expanded','false');
  toggle.onclick=()=>{
    const open=details.inert;
    details.inert=!open;
    toggle.setAttribute('aria-expanded',String(open));
    card.classList.toggle('expanded',open);
    if (!open) return;
    const inner=node('div');
    const instructions=node('div');
    inner.append(guideDemo(entry),instructions);
    for (const note of entry.notes) {
      const tip=node('p',note,'guide-note');
      tip.prepend(icon('info'));
      instructions.append(tip);
    }
    instructions.append(node('small',ui.guideSamples,'guide-samples'));
    for (const text of entry.examples) {
      const example=button('',()=>copy(text),'copy','guide-example');
      example.prepend(node('code',text));
      example.ariaLabel=ui.guideCopy+' '+text;
      instructions.append(example);
    }
    details.replaceChildren(inner);
    const list=$('#guideResults');
    const position=()=>{
      if (!details.inert && card.isConnected && !guide.hidden) {
        list.scrollBy({top:card.getBoundingClientRect().top-list.getBoundingClientRect().top-18,
          behavior:reduced.matches?'instant':'smooth'});
      }
    };
    position();
    // At the end of the list the final scroll range exists only after expansion.
    if (!reduced.matches) details.ontransitionend=event=>{
      if (event.target!==details || event.propertyName!=='grid-template-rows') return;
      details.ontransitionend=null;
      position();
    };
  };
  card.append(head,details);
  return card;
}

const guideFavorites=new Set();
function renderGuide() {
  document.title=ui.guide+' · Darkvion';
  $('#guideTitle').textContent=ui.guide;
  $('#leaveGuide').ariaLabel=ui.back;
  const query=$('#query'), filters=$('#filters'), results=$('#guideResults'), favorites=$('#guideStars');
  query.placeholder=query.ariaLabel=ui.guideSearch;
  favorites.ariaLabel=favorites.title=ui.guideStars;
  const storageKey='darkvion.guide.'+(me?.telegram_id || 'guest');
  try {
    const saved=JSON.parse(localStorage.getItem(storageKey));
    if (Array.isArray(saved)) {
      guideFavorites.clear();
      saved.forEach(key=>guideFavorites.add(key));
    }
  } catch {}
  const groups={all:ui.guideAll,tools:ui.guideTools,modes:ui.guideModes,bot:ui.guideBot};
  let selected=filters.querySelector('[aria-pressed=true]')?.dataset.group || 'all';
  const entries=guideEntries().map(item=>({
    ...item,key:item.group+':'+item.name,
    search:[item.title,item.summary,...item.notes,...item.examples].join(' ').toLowerCase()
  }));
  function save() {
    try {localStorage.setItem(storageKey,JSON.stringify([...guideFavorites]));} catch {}
    if (favorites.getAttribute('aria-pressed')==='true') filter();
  }
  function filter() {
    const term=query.value.trim().toLowerCase();
    const starred=favorites.getAttribute('aria-pressed')==='true';
    const found=entries.filter(item=>(!starred || guideFavorites.has(item.key)) && item.search.includes(term));
    for (const tab of filters.children) {
      const group=tab.dataset.group;
      tab.setAttribute('aria-pressed',String(group===selected));
      tab.lastChild.textContent=group==='all'?found.length:found.filter(item=>item.group===group).length;
    }
    filters.style.setProperty('--tab',Object.keys(groups).indexOf(selected));
    results.replaceChildren();
    results.scrollTop=0;
    const matches=selected==='all'?found:found.filter(item=>item.group===selected);
    $('#guideCount').textContent=matches.length;
    if (!matches.length) {
      const empty=node('div','','guide-empty');
      empty.append(icon(starred?'star':'search'),node('p',starred && !guideFavorites.size?ui.guideNoStars:ui.guideEmpty));
      results.append(empty);
      return;
    }
    const ordered=Object.keys(groups).flatMap(group=>matches.filter(item=>item.group===group));
    let offset=0;
    function nextBatch() {
      const batch=document.createDocumentFragment();
      const start=offset;
      const end=Math.min(offset+24,ordered.length);
      for (;offset<end;offset++) {
        const entry=ordered[offset];
        if (ordered[offset-1]?.group!==entry.group) {
          const heading=node('h3',groups[entry.group]);
          if (entry.group==='tools' || (entry.group==='modes' && selected==='modes')) {
            heading.append(button(ui.prefix+' · '+(me?.command_prefix || '. / !'),me?openSettings:profile,'chevron-right',''));
          }
          batch.append(heading);
          if (entry.group==='tools' && !term && !starred) {
            const tip=node('p',ui.guideIntro,'guide-intro');
            tip.prepend(icon('info'));
            batch.append(tip);
          }
        }
        const card=guideCard(entry,guideFavorites,save);
        card.style.setProperty('--delay',Math.min(offset-start,6)*28+'ms');
        batch.append(card);
      }
      if (offset<ordered.length) {
        const more=button(ui.guideMore+' · '+(ordered.length-offset),()=>{
          more.remove();
          nextBatch();
        },'arrow-down');
        batch.append(more);
      }
      results.append(batch);
    }
    nextBatch();
  }
  favorites.onclick=()=>{
    favorites.setAttribute('aria-pressed',String(favorites.getAttribute('aria-pressed')!=='true'));
    selected='all';
    filter();
  };
  filters.replaceChildren();
  for (const [group,title] of Object.entries(groups)) {
    const tab=button(title,()=>{selected=group;filter();},null,'');
    tab.dataset.group=group;
    tab.append(node('small'));
    filters.append(tab);
  }
  query.oninput=filter;
  filter();
}
