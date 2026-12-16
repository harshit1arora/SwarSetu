// Explore page: product search, EMI calculator and FAQ, moved here from the old home page.
// Translated with the same HOME_COPY strings (home-locales.js) the old home page used.
const search = document.querySelector('#product-search');
const products = [...document.querySelectorAll('.product-list a')];
const picker = document.querySelector('#site-language');
const copy = window.HOME_COPY || {en: {}};
const t = key => copy[picker.value]?.[key] || key;
const numberLocale = () => (SWAR_LANGUAGES[picker.value] || SWAR_LANGUAGES.en).locale;
const numberFormat = () => new Intl.NumberFormat(numberLocale());
function filterProducts() {
  const query = search.value.trim().toLocaleLowerCase();
  let count = 0;
  for (const product of products) {
    product.hidden = !product.textContent.toLocaleLowerCase().includes(query);
    if (!product.hidden) count++;
  }
  document.querySelector('#search-status').textContent = query ? numberFormat().format(count) + ' · ' + t('Products found') : '';
}
search.addEventListener('input', filterProducts);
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
  output.textContent = new Intl.NumberFormat(numberLocale(), {style: 'currency', currency: 'INR', maximumFractionDigits: 0}).format(payment) + ' ' + t('per month');
}
emi.addEventListener('input', estimate);
emi.addEventListener('submit', event => event.preventDefault());

// Capture stable text nodes once so language changes keep links, focus and form state.
const bindings = [];
function bindRoot(root) {
  if (!root) return;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    if (node.parentElement.closest('script,select,output,#theme,.profile-menu,#search-status')) continue;
    const key = node.data.trim();
    if (Object.hasOwn(copy.en, key)) bindings.push({node, key});
  }
  for (const el of [root, ...root.querySelectorAll('[title],[placeholder],[aria-label]')]) {
    if (el.id === 'theme') continue;
    for (const attr of ['title', 'placeholder', 'aria-label']) {
      const key = el.getAttribute(attr);
      if (Object.hasOwn(copy.en, key)) bindings.push({el, attr, key});
    }
  }
}
function renderExplore() {
  document.documentElement.lang = picker.value === 'mix' ? 'hi-Latn-IN' : numberLocale();
  for (const {node, el, attr, key} of bindings) {
    if (node) node.data = node.data.replace(/^(\s*)[\s\S]*?(\s*)$/, (_, before, after) => before + t(key) + after);
    else el.setAttribute(attr, t(key));
  }
  const home=SWAR_LANGUAGES[picker.value].home;
  document.querySelector('.intro p').textContent=[home.footProducts,home.footEmi,home.footFaq].join(' · ');
  document.title=t('Explore')+' · SwarSetu';
  filterProducts(); estimate();
}
bindRoot(document.querySelector('#site-nav'));
bindRoot(document.querySelector('main'));
document.addEventListener('swar-language', renderExplore);
document.addEventListener('DOMContentLoaded', () => { bindRoot(document.querySelector('footer')); renderExplore(); });
renderExplore();
