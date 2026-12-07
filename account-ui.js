// Sign-in page extras: loads the padlock + card scene and wires typing to it.
// account.js calls window.SwarLock.unlock() before redirecting and .shake() on errors;
// without WebGL, or with reduced motion, these stay no-ops and the static picture shows.
(() => {
  const visual = document.querySelector('.account-visual');
  const canvas = visual && visual.querySelector('.lock-canvas');
  const quiet = {pulse() {}, shake() {}, unlock() { return Promise.resolve(); }};
  window.SwarLock = quiet;
  if (!canvas) return;

  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
  function webglAvailable() {
    try {
      const probe = document.createElement('canvas');
      return Boolean(window.WebGLRenderingContext && (probe.getContext('webgl2') || probe.getContext('webgl')));
    } catch { return false; }
  }
  if (reduceMotion || !webglAvailable()) return;

  const lite = matchMedia('(max-width: 820px), (pointer: coarse)').matches;
  import('/account-scene.js')
    .then(scene => scene.start({canvas, container: visual, lite}))
    .then(lock => {
      if (!lock) return;
      window.SwarLock = lock;
      visual.classList.add('scene-ready');
    })
    .catch(() => { window.SwarLock = quiet; });

  // Typing in any sign-in field makes the shackle pulse softly.
  for (const form of document.querySelectorAll('#account-form, #mobile-form')) {
    form.addEventListener('input', () => window.SwarLock.pulse());
  }
})();
