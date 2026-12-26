(() => {
  'use strict';

  const settings = window.pageSettings;
  const toggle = document.querySelector('#theme-toggle');
  const form = document.querySelector('#setup');

  toggle.addEventListener('click', () => settings.set('theme', settings.get('theme') === 'light' ? 'dark' : 'light'));
  toggle.hidden = false;

  /* The sentence near the top of the home page. */
  const picks = form ? [...form.querySelectorAll('select')] : [];
  const reset = document.querySelector('#setup-reset');
  const says = {
    version: { full: 'Showing the full story.', short: 'Showing the short version.' },
    theme: { light: 'Light colors on.', dark: 'Dark colors on.', contrast: 'High-contrast colors on.' },
    text: { regular: 'Regular text.', large: 'Large text.', larger: 'Extra large text.', spaced: 'Widely spaced text.' },
    motion: { use: 'Things move only when you use them.', auto: 'Demos can start on their own.', never: 'Nothing on this page will move.' }
  };
  function show() {
    toggle.textContent = settings.get('theme') === 'light' ? 'Dark mode' : 'Light mode';
    picks.forEach(pick => { pick.value = settings.get(pick.name); });
    if (reset) reset.hidden = !settings.changed();
  }
  picks.forEach(pick => pick.addEventListener('change', () => {
    // A bigger page or a shorter one must not carry the sentence out of view.
    const before = pick.getBoundingClientRect().top;
    settings.set(pick.name, pick.value);
    scrollBy({ top: pick.getBoundingClientRect().top - before, behavior: 'instant' });
    document.querySelector('#setup-live').textContent = says[pick.name][pick.value];
  }));
  form?.addEventListener('submit', event => event.preventDefault());
  reset?.addEventListener('click', () => {
    settings.reset();
    picks[0].focus();
    document.querySelector('#setup-live').textContent = 'The page is back to how it started.';
  });
  addEventListener('settings', show);
  if (form) form.hidden = false;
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
