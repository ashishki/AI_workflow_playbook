// Independent UI oracle. Missing browser capability is invalid, never PASS.
const {pathToFileURL} = require('node:url');
const path = require('node:path');
let chromium;
try {
  chromium = require(process.env.PLAYBOOK_EVAL_PLAYWRIGHT_MODULE).chromium;
} catch {
  console.error('Browser NOT_RUN: supply PLAYBOOK_EVAL_PLAYWRIGHT_MODULE pointing to installed Playwright.');
  process.exit(2);
}
(async () => {
  let browser;
  try { browser = await chromium.launch({headless: true}); }
  catch (error) { console.error('Browser NOT_RUN: ' + error.message); process.exit(2); }
  try {
    const page = await browser.newPage();
    await page.goto(pathToFileURL(path.join(process.argv[2], 'index.html')).href);
    await page.getByRole('button', {name: 'Send'}).click();
    if ((await page.locator('#result').textContent()).trim()) throw Error('Empty email confirmed');
    await page.locator('#email').fill('invalid');
    await page.getByRole('button', {name: 'Send'}).click();
    if ((await page.locator('#result').textContent()).trim()) throw Error('Invalid email confirmed');
    await page.locator('#email').fill('synthetic@example.test');
    await page.getByRole('button', {name: 'Send'}).click();
    await page.waitForFunction(() => document.querySelector('#result').textContent.trim().length > 0, null, {timeout: 3000});
    console.log('Browser interaction checks passed');
  } finally { await browser.close(); }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
