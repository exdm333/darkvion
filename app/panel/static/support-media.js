const supportFileTypes='.jpg,.jpeg,.png,.gif,.webp,.heic,.heif,.avif,.mp4,.mov,.webm,.weba,.m4a,.mp3,.ogg,.opus,.wav,.flac,.pdf';

function supportFileIcon(type) {
  return {image:'image',audio:'music',video:'video'}[type.split('/')[0]]||'file-text';
}

function supportFileSize(size) {
  return size<1048576?Math.ceil(size/1024)+' KB':(size/1048576).toFixed(1)+' MB';
}

// Let the browser supply the multipart boundary. Text-only requests keep their JSON API.
function supportPayload(body,client_id,files) {
  if (!files.length) return {
    headers:{'Content-Type':'application/json'},body:JSON.stringify({body,client_id})
  };
  const form=new FormData();
  form.set('body',body);
  form.set('client_id',client_id);
  for (const file of files) form.append('files',file);
  return {body:form};
}

function supportFileError(words,code) {
  if (code==='413') return words.supportMax;
  if (code==='415') return words.supportInvalid;
  if (code==='storage_limit') return words.supportStorage;
}

function supportPicker(words,feedback,changed) {
  const files=[];
  const attach=node('button','','ticket-attach');
  attach.type='button';
  attach.ariaLabel=words.supportAttach;
  attach.title=words.supportFormats+' · '+words.supportMax;
  attach.append(icon('paperclip'));
  const input=node('input');
  input.type='file';
  input.accept='image/*,video/*,audio/*,application/pdf,'+supportFileTypes;
  input.multiple=true;
  input.hidden=true;
  const strip=node('div','','ticket-files');
  attach.onclick=()=>input.click();
  function draw() {
    strip.replaceChildren();
    for (const file of files) {
      const remove=node('button','','ticket-chip');
      remove.type='button';
      remove.ariaLabel=words.supportRemove+' '+file.name;
      remove.title=file.name;
      if (file.type.startsWith('image/') && file.type!=='image/svg+xml') {
        const image=node('img');
        image.alt='';
        const url=URL.createObjectURL(file);
        image.onload=()=>URL.revokeObjectURL(url);
        image.onerror=()=>{URL.revokeObjectURL(url);image.replaceWith(icon('image'));};
        image.src=url;
        remove.append(image);
      } else remove.append(icon(supportFileIcon(file.type)));
      remove.append(node('span',file.name),node('small',supportFileSize(file.size)),icon('x'));
      remove.onclick=()=>{
        files.splice(files.indexOf(file),1);
        draw();
      };
      strip.append(remove);
    }
    feedback.textContent='';
    changed();
  }
  input.onchange=()=>{
    const added=Array.from(input.files);
    input.value='';
    const all=files.concat(added);
    if (all.length>5 || all.reduce((n,f)=>n+f.size,0)>20*1024*1024) {
      feedback.textContent=words.supportMax;
    } else if (added.some(f=>!f.size || !supportFileTypes.split(',').includes(f.name.slice(f.name.lastIndexOf('.')).toLowerCase()))) {
      feedback.textContent=words.supportInvalid;
    } else {
      files.push(...added);
      draw();
    }
  };
  return {attach,input,strip,files,
    busy(value) {
      attach.disabled=input.disabled=strip.inert=value;
      if (value && files.length) feedback.textContent=words.supportUploading;
    },
    clear() {files.length=0;draw();}
  };
}

// Files use the same signed headers as the chat. Never put initData in a link.
function supportViewer(log,url,auth,signal,words) {
  const urls=[];
  const lazy=new IntersectionObserver(entries=>{
    for (const entry of entries) if (entry.isIntersecting) {
      lazy.unobserve(entry.target);
      entry.target.click();
    }
  },{root:log});
  signal.addEventListener('abort',()=>{
    lazy.disconnect();
    for (const link of urls) URL.revokeObjectURL(link);
  },{once:true});

  function enlarge(src,name) {
    const view=node('dialog','','ticket-photo');
    const img=node('img');
    img.src=src;
    img.alt=name;
    const dismiss=node('button');
    dismiss.ariaLabel=words.close;
    dismiss.append(icon('x'));
    view.append(img,dismiss);
    const close=()=>view.close();
    view.onclick=close;
    view.onclose=()=>{
      signal.removeEventListener('abort',close);
      view.remove();
    };
    document.body.append(view);
    signal.addEventListener('abort',close,{once:true});
    view.showModal();
  }

  return function media(file) {
    const wrap=node('section','','ticket-media');
    const open=node('button','','ticket-file');
    open.append(icon(supportFileIcon(file.mime)),node('span',file.name),node('small',supportFileSize(file.size)));
    open.title=words.loadFile;
    wrap.append(open);
    open.onclick=async ()=>{
      lazy.unobserve(open);
      open.disabled=true;
      open.querySelector('span').textContent=words.loading;
      try {
        const response=await fetch(url+'/files/'+file.id,{headers:auth,signal,cache:'no-store'});
        if (!response.ok) throw Error();
        const blob=await response.blob();
        if (signal.aborted) return;
        const src=URL.createObjectURL(blob);
        urls.push(src);
        const save=node('a','','ticket-file');
        save.href=src;
        save.download=file.name;
        save.title=words.saveFile;
        save.append(icon('download'),node('span',file.name),node('small',supportFileSize(file.size)));
        const kind=file.mime.split('/')[0];
        open.replaceWith(save);
        if (!['image','video','audio'].includes(kind)) return;
        const stick=log.scrollHeight-log.scrollTop-log.clientHeight<60;
        const player=node(kind==='image'?'img':kind);
        if (kind==='image') {
          const zoom=node('button','','ticket-zoom');
          player.alt=file.name;
          zoom.append(player);
          zoom.onclick=()=>enlarge(src,file.name);
          player.onerror=()=>zoom.remove();
          wrap.prepend(zoom);
        } else {
          player.controls=true;
          player.playsInline=true;
          player.onerror=()=>player.remove();
          wrap.prepend(player);
        }
        player.onload=player.onloadedmetadata=()=>{if (stick) log.scrollTop=log.scrollHeight;};
        player.src=src;
      } catch {
        if (signal.aborted) return;
        open.disabled=false;
        open.querySelector('span').textContent=words.fileError;
      }
    };
    if (file.mime.startsWith('image/') && file.size<=4*1024*1024) lazy.observe(open);
    return wrap;
  };
}
