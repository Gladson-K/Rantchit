// Apply the saved theme before first paint to avoid a light/dark flash.
// Kept as an external same-origin file so the strict CSP can stay
// `script-src 'self' 'wasm-unsafe-eval'` without an inline-script hash.
(function () {
  try {
    var mode = localStorage.getItem('rantchit_theme') || 'dark';
    var resolved = mode === 'auto'
      ? (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark')
      : mode;
    document.documentElement.setAttribute('data-theme', resolved);
    document.documentElement.style.colorScheme = resolved;
  } catch (e) { /* storage blocked */ }
})();
