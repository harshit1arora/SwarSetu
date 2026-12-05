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
const samples = [
  ['“I lost my debit card.”', 'Open the sandbox wallet to select your card and approve the block.'],
  ['“मेरा कार्ड खो गया है।”', 'सैंडबॉक्स वॉलेट खोलें, अपना कार्ड चुनें और उसे ब्लॉक करने की पुष्टि करें।'],
  ['“Mera debit card kho gaya hai.”', 'Sandbox wallet kholiye, apna card select kijiye aur block request confirm kijiye.']
];
let sampleIndex = 0;
document.querySelector('#next-sample').addEventListener('click', () => {
  sampleIndex = (sampleIndex + 1) % samples.length;
  const [question, answer] = samples[sampleIndex];
  document.querySelector('#sample-question').textContent = question;
  document.querySelector('#sample-answer').textContent = answer;
  document.querySelector('.preview-script').lang = ['en','hi','hi-Latn'][sampleIndex];
});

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
