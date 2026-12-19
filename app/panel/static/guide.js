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
    return {group:mode?'modes':'tools',title:prefix+name,
      summary:name==='fake'?ui.guideFake:description,notes,examples};
  });
  for (const [name,summary] of Object.entries(ui.botCommands)) {
    entries.push({group:'bot',title:'/'+name,summary,notes:[ui.guideBotHint],
      examples:name==='prefix'?['/prefix #','/prefix default']:['/'+name]});
  }
  return entries;
}

function guideCard(entry) {
  const card=node('div','','guide-card');
  const toggle=node('button','','guide-toggle');
  const label=node('span');
  label.append(node('code',entry.title),node('span',entry.summary));
  toggle.append(label,icon('chevron-right'));
  const details=node('div','','guide-details');
  const inner=node('div');
  details.inert=true;
  toggle.setAttribute('aria-expanded','false');
  toggle.onclick=()=>{
    details.inert=!details.inert;
    toggle.setAttribute('aria-expanded',String(!details.inert));
  };
  for (const note of entry.notes) inner.append(node('p',note));
  for (const text of entry.examples) {
    const example=button('',()=>copy(text),'copy','guide-example');
    example.prepend(node('code',text));
    example.ariaLabel=ui.guideCopy+' '+text;
    inner.append(example);
  }
  details.append(inner);
  card.append(toggle,details);
  return card;
}

function renderGuide() {
  document.title=ui.guide+' · Darkvion';
  $('#guideTitle').textContent=ui.guide;
  $('#leaveGuide').ariaLabel=ui.back;
  const query=$('#query'), filters=$('#filters'), results=$('#guideResults');
  query.placeholder=query.ariaLabel=ui.guideSearch;
  const groups={all:ui.guideAll,tools:ui.guideTools,modes:ui.guideModes,bot:ui.guideBot};
  let selected=filters.querySelector('[aria-pressed=true]')?.dataset.group || 'all';
  const entries=guideEntries();

  function filter() {
    const term=query.value.trim().toLowerCase();
    for (const tab of filters.children) tab.setAttribute('aria-pressed',String(tab.dataset.group===selected));
    results.replaceChildren();
    results.scrollTop=0;
    let count=0;
    for (const [group,title] of Object.entries(groups)) {
      if (selected!=='all' && selected!==group) continue;
      const matches=entries.filter(item=>item.group===group &&
        [item.title,item.summary,...item.notes,...item.examples].join(' ').toLowerCase().includes(term));
      if (!matches.length) continue;
      count+=matches.length;
      results.append(node('h3',title));
      if (group==='tools' && !term) {
        const intro=node('p',ui.guideIntro,'guide-intro');
        intro.append(button(ui.prefix+' · '+(me?.command_prefix || '. / !'),profile,'chevron-right',''));
        results.append(intro);
      }
      results.append(...matches.map(guideCard));
    }
    $('#guideCount').textContent=count;
    if (!count) results.append(node('p',ui.guideEmpty,'guide-intro'));
  }

  filters.replaceChildren();
  for (const [group,title] of Object.entries(groups)) {
    const tab=button(title,()=>{selected=group;filter();},null,'');
    tab.dataset.group=group;
    filters.append(tab);
  }
  query.oninput=filter;
  filter();
}
