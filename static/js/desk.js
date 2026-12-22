const menuButton=document.querySelector('#menu');
function showNav(open){
  document.body.classList.toggle('nav-open',open);
  menuButton.setAttribute('aria-expanded', String(open));
  if(open) document.querySelector('#navigation a').focus();
}
if(menuButton){
  menuButton.onclick=()=>showNav(!document.body.classList.contains('nav-open'));
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape' && document.body.classList.contains('nav-open')){
      showNav(false); menuButton.focus();
    }
  });
  document.addEventListener('click',e=>{
    if(!e.target.closest('#navigation,#menu')) showNav(false);
  });
}
const crop=document.querySelector('#crop');
if(crop){
  const image=document.querySelector('.viewer-doc-image');
  const buttons=Array.from(document.querySelectorAll('[data-box]'));
  const output=document.querySelector('#selection'), weak=document.querySelector('#weak');
  function pick(btn){
    buttons.forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));
    crop.hidden=!btn || !image.naturalWidth;
    if(!btn){output.textContent='No readings below this threshold.';return}
    if(!image.naturalWidth){output.textContent='Scan preview unavailable.';return}
    const [x,y,w,h]=JSON.parse(btn.dataset.box);
    const pad=Math.max(6,Math.round(h*.35));
    const left=Math.max(0,x-pad),top=Math.max(0,y-pad);
    crop.width=Math.min(image.naturalWidth-left,w+2*pad);
    crop.height=Math.min(image.naturalHeight-top,h+2*pad);
    const ctx=crop.getContext('2d');
    ctx.drawImage(image,-left,-top);
    ctx.strokeStyle='#00856f';ctx.lineWidth=1;
    ctx.strokeRect(x-left,y-top,w,h);
    output.textContent='Reading '+(buttons.indexOf(btn)+1)+' of '+buttons.length+' · '+btn.innerText.replace(/\n/g,' ');
  }
  buttons.forEach(b=>b.onclick=()=>pick(b));
  function filter(){
    buttons.forEach(b=>b.hidden=weak.checked && Number(b.dataset.score)>=Number(weak.dataset.limit));
    pick(buttons.find(b=>!b.hidden));
  }
  weak.onchange=filter;
  image.addEventListener('load',filter);
  filter();
}

// Assignment changes reload the case. Do not discard an in-progress review silently.
const ownershipForms = document.querySelectorAll('.owner-card form');
const decisionForm = document.querySelector('#review-decision');
if (decisionForm) {
  const statusField = decisionForm.elements.review_status;
  const notesField = decisionForm.elements.reviewer_notes;
  const originalStatus = statusField.value;
  const originalNotes = notesField.value;
  ownershipForms.forEach(form => form.addEventListener('submit', event => {
    const changed = statusField.value !== originalStatus || notesField.value !== originalNotes;
    if (changed && !window.confirm('Changing ownership will discard the unsaved decision and notes. Continue?')) {
      event.preventDefault();
    }
  }));
}
