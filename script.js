(() => {
  'use strict';

  const root = document.documentElement;
  const toggle = document.querySelector('#theme-toggle');
  const system = matchMedia('(prefers-color-scheme: dark)');
  const isDark = () => (root.dataset.theme ? root.dataset.theme === 'dark' : system.matches);

  function showTheme() {
    const dark = isDark();
    toggle.textContent = dark ? 'Light mode' : 'Dark mode';
    document.querySelector('meta[name="theme-color"]').content = dark ? '#131516' : '#ffffff';
  }
  // Follow the system until the visitor picks a theme.
  toggle.addEventListener('click', () => {
    root.dataset.theme = isDark() ? 'light' : 'dark';
    try { localStorage.setItem('portfolio-theme', root.dataset.theme); } catch (_) {}
    showTheme();
  });
  toggle.hidden = false;
  system.addEventListener('change', showTheme);
  showTheme();

  const links = [...document.querySelectorAll('nav a')];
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
