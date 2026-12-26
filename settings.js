/* Applies a visitor's page settings before the first paint. Loaded in <head> on every page.
   Motion is off until this runs, and stays off when the device asks for less of it. */
(() => {
  'use strict';
  const root = document.documentElement;
  const choices = {
    version: ['full', 'short'],
    theme: ['light', 'dark', 'contrast'],
    text: ['regular', 'large', 'larger', 'spaced'],
    motion: ['use', 'auto', 'never']
  };
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const dark = matchMedia('(prefers-color-scheme: dark)');
  const more = matchMedia('(prefers-contrast: more)');
  const defaults = {
    version: () => 'full',
    theme: () => (more.matches ? 'contrast' : dark.matches ? 'dark' : 'light'),
    text: () => 'regular',
    motion: () => (calm.matches ? 'never' : 'use')
  };
  let saved = {};
  try {
    saved = JSON.parse(localStorage.getItem('portfolio-settings')) || {};
    // The theme button used to keep its own entry.
    const old = localStorage.getItem('portfolio-theme');
    if (old && !saved.theme) saved.theme = old;
  } catch (_) {}

  function apply() {
    for (const name in choices) {
      if (!choices[name].includes(saved[name])) delete saved[name];
      root.dataset[name] = saved[name] || defaults[name]();
    }
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = { light: '#f8f7f0', dark: '#101b19', contrast: '#000000' }[root.dataset.theme];
    dispatchEvent(new Event('settings'));
  }
  function store() {
    try {
      localStorage.setItem('portfolio-settings', JSON.stringify(saved));
      localStorage.removeItem('portfolio-theme');
    } catch (_) {}
  }
  window.pageSettings = {
    get: name => root.dataset[name],
    changed: () => Object.keys(saved).length > 0,
    set(name, value) { saved[name] = value; store(); apply(); },
    reset() { saved = {}; store(); apply(); }
  };
  [calm, dark, more].forEach(query => query.addEventListener('change', apply));
  apply();
})();
