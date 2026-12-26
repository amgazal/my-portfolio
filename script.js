(() => {
  'use strict';

  /* "Display" in the header: how much to show, colors, text and motion. Built here so every page has the same one. */
  const settings = window.pageSettings;
  const toggle = document.querySelector('#display-toggle');
  const groups = [
    ['version', 'How much to show', { full: 'Full story', short: 'Short version' }],
    ['theme', 'Colors', { light: 'Light', dark: 'Dark', contrast: 'High contrast' }],
    ['text', 'Text', { regular: 'Regular', large: 'Large', larger: 'Largest', spaced: 'Spaced' }],
    ['motion', 'Movement', { use: 'When I use it', auto: 'On its own', never: 'None' }]
  ].filter(([name]) => name !== 'version' || document.querySelector('.brief'));
  const make = (tag, props, ...inside) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...inside);
    return node;
  };
  const reset = make('button', { type: 'button', className: 'text-button', textContent: 'Put it back' });
  const panel = make('form', { className: 'display-panel', id: 'display-panel', hidden: true },
    ...groups.map(([name, title, options]) => make('fieldset', {}, make('legend', { textContent: title }),
      make('div', { className: 'choices' }, ...Object.entries(options).map(([value, label]) =>
        make('label', {}, make('input', { type: 'radio', name, value }), make('span', { textContent: label })))))), reset);
  panel.setAttribute('aria-label', 'Display');
  const holder = make('div', { className: 'display' });
  toggle.replaceWith(holder);
  holder.append(toggle, panel);
  toggle.setAttribute('aria-controls', panel.id);

  function show() {
    groups.forEach(([name]) => { panel.elements[name].value = settings.get(name); });
    reset.hidden = !settings.changed();
  }
  function open(wanted) {
    panel.hidden = !wanted;
    toggle.setAttribute('aria-expanded', wanted);
  }
  toggle.addEventListener('click', () => open(panel.hidden));
  panel.addEventListener('change', event => settings.set(event.target.name, event.target.value));
  panel.addEventListener('submit', event => event.preventDefault());
  reset.addEventListener('click', () => { settings.reset(); toggle.focus(); });
  holder.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !panel.hidden) { open(false); toggle.focus(); }
  });
  holder.addEventListener('focusout', event => { if (event.relatedTarget && !holder.contains(event.relatedTarget)) open(false); });
  document.addEventListener('pointerdown', event => { if (!holder.contains(event.target)) open(false); });
  addEventListener('settings', show);

  // The same choice as "How much to show", next to the resume where someone in a hurry will see it.
  const version = document.querySelector('#version-toggle');
  if (version) {
    const label = () => { version.textContent = settings.get('version') === 'short' ? 'Show the full story' : 'Show the short version'; };
    version.addEventListener('click', () => settings.set('version', settings.get('version') === 'short' ? 'full' : 'short'));
    addEventListener('settings', label);
    version.hidden = false;
    label();
  }
  open(false);
  toggle.hidden = false;
  show();

  const links = [...document.querySelectorAll('.site-header nav a')];
  const sections = links.map(link => document.querySelector(link.hash));
  function updateNavigation() {
    // Choose the last section above the reading line, including short end sections.
    const readingLine = Math.min(innerHeight * 0.3, 180);
    let current = null;
    sections.forEach(section => {
      if (section.getBoundingClientRect().top <= readingLine) current = section;
    });
    if (scrollY + innerHeight >= document.documentElement.scrollHeight - 4) current = sections.at(-1);
    links.forEach(link => {
      if (current && link.hash === `#${current.id}`) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
  }
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(updateNavigation, {
      rootMargin: '-89px 0px -65% 0px', threshold: [0, 0.01, 1]
    });
    sections.forEach(section => observer.observe(section));
  }
  // Also handles the bottom of the document and viewport resizing.
  let scheduled = false;
  addEventListener('scroll', () => {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => { updateNavigation(); scheduled = false; });
  }, { passive: true });
  addEventListener('resize', updateNavigation);
  updateNavigation();
  document.getElementById('footer-year').textContent = new Date().getFullYear();
})();
