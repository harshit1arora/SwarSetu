const search = document.querySelector('#product-search');
const products = [...document.querySelectorAll('.product-list a')];
search.addEventListener('input', () => {
  const query = search.value.trim().toLocaleLowerCase();
  let count = 0;
  for (const product of products) {
    product.hidden = !product.textContent.toLocaleLowerCase().includes(query);
    if (!product.hidden) count++;
  }
  document.querySelector('#search-status').textContent = query ? count + ' products found' : '';
});
const emi = document.querySelector('#emi');
function estimate() {
  const output = emi.querySelector('output');
  if (!emi.checkValidity()) {
    output.textContent = 'Enter a valid amount, rate and term.';
    return;
  }
  const principal = emi.elements.principal.valueAsNumber;
  const rate = emi.elements.rate.valueAsNumber / 1200;
  const months = emi.elements.months.valueAsNumber;
  const payment = rate ? principal * rate / -Math.expm1(-months * Math.log1p(rate)) : principal / months;
  output.textContent = new Intl.NumberFormat('en-IN', {style:'currency',currency:'INR',maximumFractionDigits:0}).format(payment) + ' per month';
}
emi.addEventListener('input', estimate);
emi.addEventListener('submit', event => event.preventDefault());
estimate();
