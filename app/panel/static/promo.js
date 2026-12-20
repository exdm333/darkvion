// Shared by the Mini App and the external checkout.
let discount=null, promoDraft='', gift=null, promoMessage='', applying=false;

function promoField(store=false) {
  const box=document.createElement('form');
  box.className='promo-box';
  const input=document.createElement('input');
  input.placeholder=input.ariaLabel=ui.promo;
  input.autocomplete='off';
  input.autocapitalize='characters';
  input.spellcheck=false;
  input.maxLength=32;
  input.value=discount?.code||promoDraft;
  input.readOnly=!!discount;
  const action=document.createElement('button');
  const message=document.createElement('small');
  message.setAttribute('role','status');
  function update() {
    action.textContent=discount?ui.removePromo:gift?ui.activateGift:ui.applyPromo;
    action.disabled=applying||(!discount&&!input.value.trim());
    message.textContent=discount?ui.promoDiscount+' · −'+discount.percent+'%':
      gift?gift.plan+' · '+gift.days+' '+ui.promoDays:promoMessage;
  }
  input.oninput=()=>{
    promoDraft=input.value;
    promoMessage='';
    gift=null;
    update();
  };
  box.append(input,action,message);
  update();
  box.onsubmit=async event=>{
    event.preventDefault();
    if (applying) return;
    if (discount) {
      discount=null;
      promoDraft=promoMessage='';
      if (store) refreshStore();
      else renderSubscriptions(true);
      return;
    }
    const code=input.value.trim();
    if (!/^[a-zA-Z0-9_-]{4,32}$/.test(code)) {
      promoMessage=ui.promoError;
      update();
      return;
    }
    applying=true;
    box.inert=true;
    box.setAttribute('aria-busy','true');
    message.textContent=ui.loading;
    try {
      const headers=store?{}:appHeaders();
      const response=await fetch(store?'/api/store/promo':'/api/me/promo',{
        method:'POST',headers:{...headers,'Content-Type':'application/json','X-Promo-Code':code},
        body:JSON.stringify(store?login:{activate:!!gift})
      });
      if (!response.ok) throw Error(response.status);
      const result=await response.json();
      gift=null;
      promoMessage='';
      if (result.percent) discount=result;
      else if (result.end) {
        promoDraft='';
        promoMessage=ui.promoGift+' · '+result.plan+' · '+dateLabel(result.start)+' — '+dateLabel(result.end);
        await refreshPremium();
      } else gift=result;
    } catch (error) {
      gift=null;
      promoMessage=error.message==='429'?ui.promoLimit:error.message==='401'?ui.retryLogin:ui.promoError;
    } finally {
      applying=false;
      if (store) refreshStore();
      else renderSubscriptions(true);
    }
  };
  return box;
}
