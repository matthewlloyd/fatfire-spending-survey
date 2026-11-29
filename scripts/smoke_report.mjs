import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

function testPage() {
  const verify = (condition, message) => {
    if (!condition) throw new Error(message);
  };
  const select = (query) => document.querySelector(query);
  const number = (n) => n.toLocaleString('en-US');
  const records = window.DATA.records;
  const paired = (row) => row.nw && row.sp;
  const fields = ['rel', 'kids', 'work', 'verification'];
  const options = (field) => [...document.querySelectorAll(`.fbtn[data-f="${field}"]`)];
  const count = select('#fcount');
  const reset = select('#freset');
  const checkHeadline = () => {
    verify(select('.lede').textContent.includes(number(records.length)), 'Household total');
    const mast = select('.mast-meta').textContent;
    verify(mast.includes(number(records.filter(paired).length)), 'Paired total');
    verify(mast.includes(number(window.CHUBBY.length)), 'ChubbyFIRE total');
  };
  checkHeadline();
  verify(select('#scatter svg') && select('#panel-chart svg'), 'Default charts');
  const initial = count.textContent;
  const combinations = fields.reduce(
    (sets, field) => sets.flatMap((set) => options(field).map((button) => [...set, button])), [[]],
  );
  verify(records.some((row) => row.verified === true), 'Missing archived moderator flair');
  for (const buttons of combinations) {
    buttons.forEach((button) => {
      if (button.getAttribute('aria-pressed') !== 'true') button.click();
    });
    const active = buttons.some((button) => button.dataset.v !== 'all');
    const matches = (row) => buttons.every(({ dataset: { f, v } }) => {
      if (v === 'all') return true;
      if (f === 'kids') return row.kids === (v === 'yes');
      if (f === 'verification') return row.verified === true;
      return row[f] === v;
    });
    const matching = records.filter(matches);
    const expected = active
      ? `${number(matching.length)} of ${number(records.length)} households match`
      : `All ${number(records.length)} households`;
    verify(count.textContent.startsWith(expected), 'Filtered household total');
    verify(count.textContent.includes(`${number(matching.filter(paired).length)} give net worth and spend`), 'Filtered paired total');
    verify(!/NaN|Infinity/.test(select('#c-fit').textContent), 'Invalid comparison estimate');
    verify(reset.hidden !== active, 'Clear-filters visibility');
    verify(buttons.every((button) => button.getAttribute('aria-pressed') === 'true'), 'Selected buttons');
    if (buttons.at(-1).dataset.v === 'verified') {
      const panelCount = [...document.querySelectorAll('#panel-table tbody th + td')]
        .reduce((total, cell) => total + Number(cell.textContent), 0);
      verify(panelCount === window.PANEL.filter(matches).length, 'Filtered panel total');
      verify(select('#chubby-results').hidden && !select('#chubby-verification').hidden, 'Comparison requires both forums');
      const verifiedProfiles = [...document.querySelectorAll('#profile-list a')];
      verify(verifiedProfiles.every((a) => matching.some((row) => row.verified && row.url === a.href)), 'Profile belongs to verified cohort');
    }
  }
  reset.click();
  verify(count.textContent === initial, 'Clear filters restores the totals');
  verify(!select('#chubby-results').hidden && select('#chubby-verification').hidden, 'Clear filters restores the forum comparison');
  verify(fields.every((field) => options(field)[0].getAttribute('aria-pressed') === 'true'), 'Clear filters restores the buttons');
}

const reportPath = new URL('../public/index.html', import.meta.url);
const html = readFileSync(reportPath, 'utf-8').replace(/<link rel="[^"]+" href="https:\/\/fonts\.[^"]+"[^>]*>\n/g, '');
const working = mkdtempSync(join(tmpdir(), 'fatfire-smoke-'));
try {
  const path = join(working, 'index.html');
  const test = `<script>try { (${testPage.toString()})(); document.body.dataset.smoke = 'passed'; }
  catch (error) { document.body.dataset.smoke = error.message; }</script>`;
  writeFileSync(path, html.replace('</body>', `${test}\n</body>`));
  const chrome = process.env.CHROME_BIN || (process.platform === 'darwin'
    ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    : 'google-chrome');
  const result = spawnSync(chrome, [
    '--headless', '--no-sandbox', '--disable-gpu', '--disable-background-networking',
    `--user-data-dir=${join(working, 'profile')}`, '--dump-dom', pathToFileURL(path).href,
  ], { encoding: 'utf-8', maxBuffer: 8 * 1024 * 1024, timeout: 60_000 });
  if (result.error) throw result.error;
  assert.equal(result.status, 0, result.stderr.slice(-2000));
  const outcome = result.stdout.match(/<body[^>]+data-smoke="([^"]+)"/)?.[1];
  assert.equal(outcome, 'passed', 'The page or a filter did not render as expected.');
  console.log('Report rendered and all 54 filter combinations passed.');
} finally {
  rmSync(working, { recursive: true, force: true });
}
