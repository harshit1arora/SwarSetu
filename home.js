const search = document.querySelector('#product-search');
const products = [...document.querySelectorAll('.product-list a')];
const picker=document.querySelector('#site-language');
const t=key=>HOME_COPY[picker.value]?.[key]||key;
const numberLocale=()=>SWAR_LANGUAGES[picker.value].locale;
const numberFormat=()=>new Intl.NumberFormat(numberLocale());
function filterProducts() {
  const query = search.value.trim().toLocaleLowerCase();
  let count = 0;
  for (const product of products) {
    product.hidden = !product.textContent.toLocaleLowerCase().includes(query);
    if (!product.hidden) count++;
  }
  document.querySelector('#search-status').textContent = query ? numberFormat().format(count)+' · '+t('Products found') : '';
}
search.addEventListener('input',filterProducts);
const emi = document.querySelector('#emi');
function estimate() {
  const output = emi.querySelector('output');
  if (!emi.checkValidity()) {
    output.textContent = t('Enter a valid amount, rate and term.');
    return;
  }
  const principal = emi.elements.principal.valueAsNumber;
  const rate = emi.elements.rate.valueAsNumber / 1200;
  const months = emi.elements.months.valueAsNumber;
  const payment = rate ? principal * rate / -Math.expm1(-months * Math.log1p(rate)) : principal / months;
  output.textContent = new Intl.NumberFormat(numberLocale(), {style:'currency',currency:'INR',maximumFractionDigits:0}).format(payment) + ' '+t('per month');
}
emi.addEventListener('input', estimate);
emi.addEventListener('submit', event => event.preventDefault());
const samples=[
  ['“I lost my debit card.”','Open the sandbox wallet to select your card and approve the block.'],
  ['How do I replace a damaged card?','replacementAnswer'],
  ['What documents do I need for a savings account?','kycAnswer']
];
let sampleIndex=0;
function showSample(){
  const [question,answer]=samples[sampleIndex];
  document.querySelector('#sample-question').textContent=t(question);
  document.querySelector('#sample-answer').textContent=t(answer);
}
document.querySelector('#next-sample').onclick=()=>{sampleIndex=(sampleIndex+1)%samples.length;showSample();};

// Capture stable text nodes once so language changes preserve links, focus and form state.
const bindings=[];
function bindRoot(root){
  if(!root)return;
  const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  let node;
  while(node=walker.nextNode()){
    if(node.parentElement.closest('script,select,output,#theme,.profile-menu,#sample-question,#sample-answer,#search-status'))continue;
    const key=node.data.trim();
    if(Object.hasOwn(HOME_COPY.en,key))bindings.push({node,key});
  }
  for(const el of [root,...root.querySelectorAll('[title],[placeholder],[aria-label]')]){
    if(el.id==='theme')continue;
    for(const attr of ['title','placeholder','aria-label']){
      const key=el.getAttribute(attr);
      if(Object.hasOwn(HOME_COPY.en,key))bindings.push({el,attr,key});
    }
  }
}
function renderLanding(){
  const code=picker.value;
  document.documentElement.lang=code==='mix'?'hi-Latn-IN':numberLocale();
  document.title=t('SwarSetu · Personal banking guide');
  for(const {node,el,attr,key} of bindings){
    if(node)node.data=node.data.replace(/^(\s*)[\s\S]*?(\s*)$/,(_,before,after)=>before+t(key)+after);
    else el.setAttribute(attr,t(key));
  }
  filterProducts();estimate();showSample();
}
bindRoot(document.querySelector('#site-nav'));
bindRoot(document.querySelector('main'));
document.addEventListener('swar-language',renderLanding);
document.addEventListener('DOMContentLoaded',()=>{bindRoot(document.querySelector('footer'));renderLanding();});
renderLanding();

// Static wireframe voice sculpture. Draw only when the preview changes size.
const orbit = document.querySelector('.voice-orbit');
function drawOrbit() {
  const ctx = orbit.getContext('2d');
  if (!ctx) return;
  const {width, height} = orbit.getBoundingClientRect();
  const scale = Math.min(window.devicePixelRatio || 1, 2);
  orbit.width = Math.round(width * scale);
  orbit.height = Math.round(height * scale);
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  ctx.translate(width / 2, height / 2);
  ctx.rotate(-0.28);
  const radius = Math.min(width * .42, height * .43);
  for (let band = 1; band < 58; band++) {
    const latitude = Math.PI * band / 58;
    ctx.beginPath();
    for (let j = 0; j <= 160; j++) {
      const angle = j * Math.PI / 80;
      const ring = Math.sin(latitude) * (1 + .14 * Math.sin(angle * 3 + latitude * 4));
      const x = radius * 1.35 * ring * Math.cos(angle);
      const y = radius * (.8 * Math.cos(latitude) + .36 * ring * Math.sin(angle));
      if (j === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = band < 30 ? 'rgba(143,249,212,.72)' : 'rgba(255,189,147,.64)';
    ctx.lineWidth = .85;
    ctx.stroke();
  }
}
new ResizeObserver(drawOrbit).observe(orbit);
