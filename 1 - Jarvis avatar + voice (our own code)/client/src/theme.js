// (Ported from our Riko-build add-on, 10/20. Own code.)
// Light / dark backdrop behind her (the 3D canvas is transparent, so this is
// just the page background). Remembered per browser.
const MOON = '<svg class="icon" viewBox="0 0 24 24"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';
const SUN = '<svg class="icon" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4.5"/><g stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 1.5v2.5M12 20v2.5M1.5 12H4M20 12h2.5M4.6 4.6l1.8 1.8M17.6 17.6l1.8 1.8M4.6 19.4l1.8-1.8M17.6 6.4l1.8-1.8"/></g></svg>';

function apply(dark, btn) {
  document.body.classList.toggle('theme-dark', dark);
  btn.innerHTML = dark ? SUN : MOON;
  btn.title = dark ? 'Switch to light background' : 'Switch to dark background';
}

export function initThemeToggle() {
  let dark = true;   // Alex prefers dark (2026-10-20): dark unless light was picked on this device
  try { dark = localStorage.getItem('alexa-theme') !== 'light'; } catch (e) {}
  const btn = document.createElement('button');
  btn.className = 'toggle-button toggle-theme';
  document.body.appendChild(btn);
  apply(dark, btn);
  btn.addEventListener('click', () => {
    dark = !dark;
    apply(dark, btn);
    try { localStorage.setItem('alexa-theme', dark ? 'dark' : 'light'); } catch (e) {}
  });
}
