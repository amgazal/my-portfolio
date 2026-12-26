const { test, expect } = require('@playwright/test');
const { AxeBuilder } = require('@axe-core/playwright');

const pages = ['/', '/projects/relay/', '/projects/resolve/', '/projects/what-gets-fixed/', '/projects/what-breaks-linux/', '/projects/beyond-the-crowds/'];
const looks = [{ theme: 'light' }, { theme: 'dark' }, { theme: 'contrast' }, { theme: 'light', version: 'short', text: 'larger' }];

test.beforeEach(({ page }) => {
  page.on('pageerror', error => { throw error; });
});

for (const path of pages) {
  test(`${path} passes the automated accessibility checks in every look`, async ({ page }) => {
    for (const look of looks) {
      await page.goto(path);
      await page.evaluate(saved => localStorage.setItem('portfolio-settings', JSON.stringify(saved)), look);
      await page.reload({ waitUntil: 'networkidle' });
      const { violations } = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'])
        .options({ rules: { 'color-contrast-enhanced': { enabled: true } } })
        .analyze();
      expect(violations.map(v => `${v.id}: ${v.nodes.map(n => n.target).join(', ')}`), JSON.stringify(look)).toEqual([]);
    }
  });

  test(`${path} fits every screen, and has one heading at the top`, async ({ page }) => {
    for (const width of [320, 390, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(path);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `${width}px`).toBeLessThanOrEqual(0);
    }
    await expect(page.locator('h1')).toHaveCount(1);
  });

  test(`${path} has no broken links or files on this site`, async ({ page, request }) => {
    await page.goto(path);
    const links = await page.evaluate(() => [...document.querySelectorAll('[href], [src], [data-src]')]
      .map(node => new URL(node.getAttribute('href') || node.getAttribute('src') || node.dataset.src, location.href).href));
    for (const link of new Set(links)) {
      const url = new URL(link);
      if (url.origin !== new URL(page.url()).origin) continue;
      const response = await request.get(url.pathname);
      expect(response.status(), url.pathname).toBe(200);
      if (url.hash) expect(await response.text(), link).toContain(`id="${url.hash.slice(1)}"`);
    }
  });
}

test('someone in a hurry can switch to the short version from the top', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Show the short version' }).click();
  await expect(page.locator('#relay-board')).toBeHidden();
  await expect(page.locator('#relay .brief')).toBeVisible();
  await page.reload();
  await page.getByRole('button', { name: 'Show the full story' }).click();
  await expect(page.locator('#relay-board')).toBeVisible();
});

test('Resolve asks its questions and hands over the answers', async ({ page }) => {
  await page.goto('/');
  const question = page.locator('#resolve-question');
  const first = await question.textContent();
  await page.locator('#resolve-answers').getByRole('button', { name: 'Yes' }).click();
  await expect(question).not.toHaveText(first);
  await expect(page.locator('#resolve-facts > div')).toHaveCount(2);
});

test('a crashed worker’s job goes to someone else', async ({ page }) => {
  await page.goto('/');
  await page.locator('#relay-toggle').click();
  await page.getByRole('button', { name: 'Crash worker 1' }).click();
  await expect(page.locator('.lane.down')).toHaveCount(1);
  await expect(page.locator('.cell.recovered').first()).toBeVisible({ timeout: 30_000 });
});

test('the study’s demo counts details, not words', async ({ page }) => {
  await page.goto('/');
  const result = page.locator('#fixed-result');
  await page.getByLabel('Report a problem with your browser').fill('It is broken. '.repeat(50));
  await expect(result).toHaveText('About 9 in 100 like this got fixed');
  await page.getByRole('button', { name: 'Show me a clearer one' }).click();
  await expect(result).not.toHaveText('About 9 in 100 like this got fixed');
});

test('bigger Linux changes break more often, and Layer dresses for the cold', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Lines changed').fill('6');
  await expect(page.locator('#kernel-result')).toHaveText('33 in 100 needed a fix within a year');
  await expect(page.locator('#kernel-dots .on')).toHaveCount(33);
  await page.getByLabel('Feels like').fill('20');
  await expect(page.locator('#layer-items')).toContainText('parka');
});

test('the page still reads without JavaScript', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto('http://127.0.0.1:8123/');
  await expect(page.locator('#relay')).toContainText('I killed workers partway through 10,003 real jobs');
  await context.close();
});

test('Relay stays reachable from the introduction and the project in reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await expect(page.locator('.intro #relay-board')).toBeVisible();
  await page.locator('#simulation a').click();
  await expect(page).toHaveURL(/#relay$/);
  await page.locator('#relay a[href="#simulation"]').click();
  await expect(page.locator('#relay-toggle')).toBeInViewport();
  await page.getByRole('button', { name: 'Next step' }).click();
  await expect(page.locator('#relay-toggle')).toHaveText('Next step');
});

test('next project links visit each article once and return to Relay', async ({ page }) => {
  await page.goto('/projects/relay/');
  const visited = new Set();
  for (let i = 1; i < pages.length; i++) {
    visited.add(new URL(page.url()).pathname);
    await page.locator('.next-study a').click();
  }
  expect([...visited].sort()).toEqual(pages.slice(1).sort());
  await expect(page).toHaveURL(/\/projects\/relay\/$/);
});

test('the mobile display controls remain usable with enlarged text and a saved theme', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 700 });
  await page.goto('/');
  await page.locator('#display-toggle').click();
  await page.getByLabel('Dark', { exact: true }).check();
  await page.getByLabel('Largest').check();
  await page.keyboard.press('Escape');
  for (const path of pages) {
    await page.goto(path);
    await page.evaluate(() => document.fonts.ready);
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await expect(page.locator('html')).toHaveAttribute('data-text', 'larger');
    expect(await page.evaluate(() => document.documentElement.scrollWidth), path).toBe(320);
  }
});

test('paused Relay jobs stay inside their tracks after resizing', async ({ page }) => {
  await page.setViewportSize({ width: 900, height: 1200 });
  await page.goto('/');
  await page.setViewportSize({ width: 320, height: 700 });
  await expect.poll(() => page.locator('.track .job:visible').evaluateAll(jobs =>
    jobs.length > 0 && jobs.every(job =>
      job.getBoundingClientRect().right <= job.parentElement.getBoundingClientRect().right)
  )).toBe(true);
});
