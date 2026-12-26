const { defineConfig } = require('@playwright/test');

module.exports = defineConfig({
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  use: {
    baseURL: 'http://127.0.0.1:8123',
    // Lets a machine without Playwright's own browser use one it already has.
    launchOptions: { executablePath: process.env.CHROMIUM_PATH }
  },
  webServer: {
    command: 'python3 -m http.server 8123 --bind 127.0.0.1 --directory ..',
    url: 'http://127.0.0.1:8123',
    reuseExistingServer: !process.env.CI
  }
});
