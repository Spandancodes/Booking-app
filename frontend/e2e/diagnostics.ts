import {test} from '@playwright/test';
import {mkdir, writeFile} from 'node:fs/promises';

// Raw Playwright traces record cookies, form values and Mailpit bodies. Keep
// only method, status and timing. Mask all inputs in failure screenshots.
const events = new WeakMap<object, string[]>();
test.beforeEach(async ({page}) => {
  const trace: string[] = [];
  events.set(page, trace);
  page.on('response', response => {
    const path = new URL(response.url()).pathname;
    const route = path.startsWith('/api/v1/') ? path : response.request().resourceType();
    trace.push([Date.now(), response.request().method(), route, response.status()].join(' '));
  });
});
test.afterEach(async ({page}, info) => {
  if (info.status === info.expectedStatus || !process.env.CI) return;
  const dir = '/artifacts/failures/' + info.title.split(' ')[0] + '-' + Date.now();
  await mkdir(dir, {recursive:true});
  await writeFile(dir + '/network.trace', (events.get(page) ?? []).join('\n'));
  if (!page.isClosed()) await page.screenshot({
    path: dir + '/failure.png', mask: [page.locator('input, textarea')], timeout: 5000
  });
});
