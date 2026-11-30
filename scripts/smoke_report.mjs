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
  const fields = ['rel', 'kids', 'work', 'col', 'verification'];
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
    const balances = matching.filter((row) => row.assets);
    const budgets = balances.filter((row) => row.assets.spend);
    const homes = matching.filter((row) => row.primaryHome);
    const expected = active
      ? `${number(matching.length)} of ${number(records.length)} households match`
      : `All ${number(records.length)} households`;
    verify(count.textContent.startsWith(expected), 'Filtered household total');
    verify(count.textContent.includes(`${number(matching.filter(paired).length)} give net worth and spend`), 'Filtered paired total');
    verify(!/NaN|Infinity/.test(select('#c-fit').textContent), 'Invalid comparison estimate');
    verify(select('#asset-n').textContent === number(balances.length), 'Filtered balance-sheet total');
    verify(select('#asset-budget-count').textContent === `${number(budgets.length)} with actual spending`, 'Filtered balance-sheet spending total');
    const assetTableCount = [...document.querySelectorAll('#asset-table tbody th + td')]
      .reduce((total, cell) => total + Number(cell.textContent), 0);
    verify(assetTableCount === balances.length, 'Balance-sheet rows sum to the selected total');
    verify((select('#asset-spend-investable').textContent === '–') === (budgets.length < 5), 'Small spending groups are suppressed');
    verify(select('#home-n').textContent === number(homes.length), 'Filtered primary-home total');
    const homeTableCount = [...document.querySelectorAll('#home-table tbody th + td')]
      .reduce((total, cell) => total + Number(cell.textContent), 0);
    verify(homeTableCount === homes.length, 'Primary-home rows sum to the selected total');
    verify((select('#home-median').textContent === '–') === (homes.length < 5), 'Small primary-home groups are suppressed');
    if (homes.length < 20) verify(select('#home-fit').hidden, 'Small primary-home fits are suppressed');
    verify(reset.hidden !== active, 'Clear-filters visibility');
    verify(buttons.every((button) => button.getAttribute('aria-pressed') === 'true'), 'Selected buttons');
    const onlyVerified = buttons.at(-1).dataset.v === 'verified';
    const costBand = buttons.find((button) => button.dataset.f === 'col').dataset.v;
    if (onlyVerified || costBand !== 'all') {
      const panelCount = [...document.querySelectorAll('#panel-table tbody th + td')]
        .reduce((total, cell) => total + Number(cell.textContent), 0);
      verify(panelCount === window.PANEL.filter(matches).length, 'Filtered panel total');
      const spells = [...document.querySelectorAll('#decomp-table tbody tr')].filter((row) =>
        ['All working', 'Retired or semi-retired'].includes(row.querySelector('th')?.textContent));
      const spellCount = spells.reduce((total, row) => total + Number(row.querySelector('td').textContent), 0);
      verify(spellCount === window.DECOMP.filter(matches).length, 'Filtered decomposition total');
    }
    if (onlyVerified) {
      verify(select('#chubby-results').hidden && !select('#chubby-verification').hidden, 'Comparison requires both forums');
      const verifiedProfiles = [...document.querySelectorAll('#profile-list a')];
      verify(verifiedProfiles.every((a) => matching.some((row) => row.verified && row.url === a.href)), 'Profile belongs to verified cohort');
    } else if (costBand !== 'all') {
      verify(select('#c-n').textContent === number(window.CHUBBY.filter(matches).length), 'Filtered ChubbyFIRE total');
    }
  }
  reset.click();
  verify(count.textContent === initial, 'Clear filters restores the totals');
  verify(select('#asset-ranges .asset-median') && !select('#asset-near-ten').hidden, 'Clear filters restores the asset exhibit');
  verify(select('#home-ranges .asset-median') && !select('#home-fit').hidden, 'Clear filters restores the primary-home exhibit');
  verify(!select('#chubby-results').hidden && select('#chubby-verification').hidden, 'Clear filters restores the forum comparison');
  verify(fields.every((field) => options(field)[0].getAttribute('aria-pressed') === 'true'), 'Clear filters restores the buttons');

  const form = select('#compare-form');
  const clear = select('#compare-clear');
  const input = (field) => select('#compare-' + field);
  const marker = (chart) => select('#' + chart + ' [data-comparison-marker]');
  const charts = ['nw-hist', 'spend-hist', 'scatter', 'income-ranges', 'age-chart', 'asset-ranges', 'home-ranges'];
  const medianFigures = () => [...document.querySelectorAll('.ledger .fig')].map((node) => node.textContent).join('|');
  const unplotted = medianFigures();
  select('#household-comparison').open = true;
  verify([...form.querySelectorAll('input')].every((field) => !field.name), 'Personal figures are absent from form submissions');

  input('nw').value = 'twelve';
  form.requestSubmit();
  verify(!select('#compare-error').hidden && document.activeElement === input('nw'), 'Invalid comparison amount is reported at its input');
  verify(charts.every((chart) => !marker(chart)), 'Invalid figures are never plotted');

  for (const [field, value] of Object.entries({nw: '$14M', sp: '250K', inc: '650,000', age: '47', home: '2.6M', investable: '10M'})) {
    input(field).value = value;
  }
  form.requestSubmit();
  verify(charts.every((chart) => marker(chart)), 'Your household is shown on every matching chart');
  verify(select('#compare-links').childElementCount === 6, 'Links target the available comparisons');
  verify(select('#scatter-comparison').textContent.includes('1.8%'), 'Own spending percentage uses the submitted net worth');
  verify(Math.abs(parseFloat(marker('asset-ranges').style.left) - 100 * 10 / 14) < 0.01, 'Own asset share is positioned on the percent axis');
  verify(count.textContent === initial && medianFigures() === unplotted, 'Personal figures leave peer statistics unchanged');

  options('col').find((button) => button.dataset.v === 'VHCOL').click();
  verify(count.textContent.startsWith('468 of 2,190') && charts.every((chart) => marker(chart)), 'Changing the peer group keeps the comparison');
  reset.click();
  verify(count.textContent === initial && charts.every((chart) => marker(chart)), 'Clearing filters leaves the comparison visible');

  input('nw').value = '250M';
  input('sp').value = '25K';
  input('age').value = '85';
  form.requestSubmit();
  for (const chart of ['scatter', 'age-chart']) {
    const [, , width, height] = select('#' + chart + ' svg').getAttribute('viewBox').split(' ').map(Number);
    const [, x, y] = marker(chart).querySelector('path').getAttribute('d').split(' ').slice(0, 3).map(Number);
    verify(x >= 0 && x <= width && y >= 0 && y <= height, 'Out-of-range figures fit the expanded axes');
  }

  clear.click();
  verify(charts.every((chart) => !marker(chart)) && select('#compare-links').hidden && medianFigures() === unplotted, 'Clearing figures removes comparisons and preserves survey metrics');
  input('inc').value = '0';
  form.requestSubmit();
  verify(!select('#income-comparison').hidden && select('#income-comparison-note').textContent.includes('$0'), 'Income alone shows a comparison, including zero income');
  verify(charts.every((chart) => !marker(chart)), 'Missing inputs do not create incomplete chart points');
  clear.click();
  input('nw').value = '-50K';
  input('sp').value = '10K';
  form.requestSubmit();
  verify(marker('nw-hist') && marker('spend-hist') && !marker('scatter'), 'Negative net worth appears in a band while log plots use positive figures');
  clear.click();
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
  console.log('Report rendered. All 270 filter combinations and household comparison checks passed.');
} finally {
  rmSync(working, { recursive: true, force: true });
}
