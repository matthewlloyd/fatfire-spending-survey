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
  const pairedCount = select('#f-paired');
  const reset = select('#freset');
  const scopeDetail = (button) => document.getElementById(button.getAttribute('aria-describedby')).textContent;
  const ledgerBadge = (id) => select('#' + id).parentElement.querySelector('.stat-badge');
  const summaryFinding = select('#h-summary .findings li:first-child');
  const originalFinding = summaryFinding.textContent;
  const homeCosts = select('#home-running-cost-table');
  const fixedHomeCosts = homeCosts.textContent;
  const usBenchmark = select('#us-population-benchmark');
  const fixedUsBenchmark = usBenchmark.textContent;
  const usBenchmarkRows = [...select('#us-population-table').tBodies[0].rows];
  verify(usBenchmark.closest('#h-dist') && usBenchmark.querySelector('[data-stat-kind="fixed"]') &&
    usBenchmark.querySelector('a[href="https://www.federalreserve.gov/econres/scfindex.htm"]') &&
    usBenchmarkRows.length === 2 &&
    usBenchmarkRows.every((row) => row.cells.length === 4 && row.querySelectorAll('td small').length === 3),
    'U.S. benchmarks show both measures with national ranks and fixed scope');
  const trajectories = select('#retirement-trajectories');
  const fixedTrajectories = trajectories.textContent;
  const forumReview = select('#other-source-communities');
  const forumCounts = [...forumReview.querySelector('table').tBodies[0].rows];
  const sourceRecords = [...forumReview.querySelectorAll('details tbody tr')];
  const totals = forumCounts
    .reduce((sum, row) => sum + Number(row.cells[1].textContent) + Number(row.cells[2].textContent), 0);
  verify(forumCounts.length > 0 && sourceRecords.length === totals && forumCounts.every((row) =>
    sourceRecords.filter((record) => record.cells[0].firstChild.textContent === row.cells[0].textContent).length ===
      Number(row.cells[1].textContent) + Number(row.cells[2].textContent)) &&
    sourceRecords.every((row) => row.querySelector('a[href^="https://"]')) &&
    forumReview.querySelector('[data-stat-kind="fixed"]'),
    'The supplemental forum counts reconcile to their fixed, source-linked spending records');
  const henry = select('#henry-spending');
  const fixedHenry = henry.textContent;
  const henryBands = [...henry.querySelectorAll('#henry-income-table tbody tr')];
  const henrySources = [...henry.querySelectorAll('#henry-household-table tbody tr')];
  verify(henry.closest('#h-income') && select('#h-income .exhibit-contents a[href="#henry-spending"]') &&
    forumReview.querySelector('a[href="#henry-spending"]') && henry.querySelector('[data-stat-kind="fixed"]') &&
    henryBands.length === 3 && henryBands.every((row) => row.querySelectorAll('td small').length === 2) &&
    henrySources.length > 0 && henrySources.every((row) => row.querySelector('a[href^="https://www.reddit.com/r/HENRYfinance/"]')),
    'HENRYfinance comparison has income bands, firsthand sources, navigation and fixed scope');
  const boundedHenrySource = henrySources.find((row) => row.querySelector('a[href$="/nfpf2tj/"]'));
  verify(boundedHenrySource?.cells[2].firstChild.textContent === '≤$60,000' &&
    henryBands[0].cells[1].firstChild.textContent === '$120K' &&
    henryBands[0].cells[1].querySelector('small').textContent === '$92K–$155K · n=8',
    'HENRYfinance comparison preserves the spending ceiling and uses the quartiles determined by it');
  const henryPlot = select('#henry-wealth-chart');
  const henryPlotPoints = window.HENRY_POINTS;
  verify(select('#h-scatter a[href="#henry-wealth"]') && select('#h-chubby a[href="#henry-wealth"]') &&
    henryPlotPoints.every(({ url }) => henryPlot.querySelector(`a[href="${url}"]`) && !select(`#scatter a[href="${url}"]`)) &&
    henryPlotPoints.length === 11 && henryPlot.querySelectorAll('[data-point-bound]').length === 3 &&
    henryPlot.querySelectorAll('[data-point-range]').length === 2,
    'HENRYfinance points link to their sources in the cross-forum plot and show source bounds and ranges');
  const spendingTrajectories = select('#spending-trajectories');
  const fixedSpendingTrajectories = spendingTrajectories.textContent;
  const retiredSpending = select('#spending-headroom [data-stat-fixed]');
  const fixedRetiredSpending = retiredSpending.textContent;
  const ultra = select('#h-ultra-spending');
  const ultraSample = () => ultra.querySelector('[data-chart-sample]');
  const ultraTable = select('#ultra-spending-table');
  const ultraRows = () => [...ultraTable.tBodies[0].rows];
  const ultraBenchmark = select('#ultra-scf-table').closest('.exhibit');
  const fixedUltraBenchmark = ultraBenchmark.textContent;
  const mistakes = select('#h-mistakes');
  const fixedMistakes = mistakes.textContent;
  const mistakeGroups = [...mistakes.querySelectorAll('.mistake-cases')];
  const mistakeContents = [...mistakes.querySelectorAll('.exhibit-contents a')];
  verify(mistakeGroups.length === 4 && mistakeContents.length === mistakeGroups.length &&
    mistakeGroups.every((group, index) =>
      mistakeContents[index].hash === '#' + group.closest('.exhibit').id &&
      [...group.children].every((item) => item.querySelector('a[href^="https://www.reddit.com/"]'))) &&
    mistakes.querySelector('[data-stat-kind="fixed"]') && select('#h-method a[href="#h-mistakes"]'),
    'The mistakes exhibit has subsection links, firsthand sources, and a fixed-scope methods note');
  const highestSpending = select('#highest-spending');
  const highestRows = () => [...select('#highest-spending-counts tbody').rows];
  const highestCases = select('#highest-spending-cases');
  const fixedHighestCases = highestCases.textContent;
  const quotedBadge = summaryFinding.querySelector('.stat-badge');
  verify(quotedBadge?.getAttribute('aria-label') === 'Fixed figures' && scopeDetail(quotedBadge).includes('original survey'),
    'Written findings are labeled as original figures');
  const statLegend = select('#report-toolbar .stat-legend');
  verify(statLegend && [...statLegend.querySelectorAll('.stat-key')].map((key) => key.dataset.statKind + ':' + key.textContent).join('|') ===
    'live:Follows filters|fixed:Fixed figures' && !quotedBadge.textContent &&
    getComputedStyle(quotedBadge, '::before').width === '6px' && quotedBadge.getBoundingClientRect().width === 24,
    'The sticky legend explains both compact statistic dots');
  const hasTrailingMarker = (node) => node.lastElementChild?.matches('.stat-scope') &&
    node.lastElementChild.previousSibling?.textContent.trim();
  verify([...document.querySelectorAll('[data-stat-live], [data-stat-fixed], .findings li > span, .ledger-value, .chart-view-meta')]
    .every(hasTrailingMarker) && hasTrailingMarker(select('#income-fit')),
    'Filter markers follow their figures, captions, and written findings');
  verify(homeCosts.tBodies.length === 2 && homeCosts.querySelectorAll('tbody td.strong').length >= 6 &&
    homeCosts.closest('#home-running-costs').querySelector('[data-stat-kind="fixed"]'),
    'Home costs show sourced ratios in separate operating and mortgage-inclusive groups');
  const retirementCases = [...trajectories.querySelectorAll('.retirement-case')];
  verify(trajectories.closest('#h-panel') && select('#portfolio-break-even [href="#retirement-trajectories"]') &&
    trajectories.querySelector('[data-stat-kind="fixed"]') && retirementCases.length >= 4 &&
    retirementCases.every((row) => row.querySelectorAll('.retirement-steps li').length >= 2 && row.querySelector('a[href^="https://www.reddit.com/"]')),
    'Retirement timelines sit within the repeat-poster exhibit, link back to sources and carry the fixed scope');
  const budgetRows = [...select('#retirement-budget-table tbody').rows];
  verify(select('#retirement-budget-results').closest('#retirement-trajectories') && budgetRows.length === 5 &&
    select('#retirement-budget-results').nextElementSibling.querySelector('[data-stat-kind="fixed"]') &&
    budgetRows.every((row) => row.querySelector('th[scope="row"]') && row.querySelector('a[href^="https://www.reddit.com/"]')),
    'Retirement budget examples carry fixed scope and firsthand source links');
  const checkHeadline = () => {
    verify(select('.lede').textContent.includes(number(records.length)), 'Household total');
    const mast = select('.mast-meta').textContent;
    verify(mast.includes(number(records.filter(paired).length)), 'Paired total');
    verify(mast.includes(number(window.CHUBBY.length)), 'ChubbyFIRE total');
  };
  checkHeadline();
  verify(select('#scatter svg') && select('#panel-chart svg'), 'Default charts');
  const spendingTrajectoryRows = [...select('#spending-trajectory-summary tbody').rows];
  const pairedSources = [...select('#spending-trajectory-sources tbody').rows];
  const pairedDots = [...select('#spending-trajectory-chart').querySelectorAll('[data-point-source]')];
  verify(spendingTrajectories.closest('#h-panel') && spendingTrajectories.querySelector('[data-stat-kind="fixed"]') &&
    spendingTrajectoryRows.map((row) => [...row.cells].slice(1).map((cell) => cell.firstChild.textContent).join('|')).join(';') ===
    '48|+10.6%|21|8|19;14|+6.0%|4|3|7;7|+6.6%|2|2|3',
    'Repeated spending shows the fixed review totals, including the work-exit subset');
  verify(pairedSources.length === 14 && pairedDots.length === 14 && select('#spending-trajectory-chart [data-equal-spending]') &&
    pairedDots.every((dot, i) => dot.href.baseVal === window.SPENDING_TRAJECTORY_POINTS[i].after.url &&
      dot.getAttribute('target') === '_blank' &&
      pairedSources[i].cells[0].querySelector('a').getAttribute('href') === window.SPENDING_TRAJECTORY_POINTS[i].before.url &&
      pairedSources[i].cells[1].querySelector('a').getAttribute('href') === window.SPENDING_TRAJECTORY_POINTS[i].after.url),
    'Spending pairs plot the publicly readable subset and link both source reports');
  verify(highestSpending.closest('#h-cats') && select('#h-ultra-spending a[href="#highest-spending"]') &&
    highestRows().map((row) => [row.cells[1].textContent, row.cells[2].textContent].join('/')).join('|') === '114/94|27/22|10/9' &&
    highestCases.tBodies[0].rows.length === 5 && [...highestCases.tBodies[0].rows].every((row) => row.querySelector('a[href^="https://www.reddit.com/"]')),
    'The highest spenders section includes the spending thresholds and firsthand examples');
  verify(select('#ultra-spending-ranges .asset-iqr') && ultraBenchmark.querySelector('[data-stat-kind="fixed"]') &&
    ultra.querySelector('#ultra-stories tbody a[href^="https://www.bogleheads.org/"]') &&
    ultraRows().slice(-2).map((row) => [...row.cells].slice(1, 5).map((cell) => cell.textContent).join('|')).join(';') ===
    '99 of 154|$400K|$269K–$589K|25;9 of 22|$677K|$447K–$812K|6',
    'High-net-worth spending shows the original upper bands, benchmark and sourced stories');
  const growthRows = () => [...document.querySelectorAll('#decomp-table tbody tr')];
  const contributionRows = () => [...document.querySelectorAll('#growth-source-chart .growth-source-track')];
  const growthColumns = (label) => [...growthRows().find((row) => row.cells[0].textContent === label).cells]
    .slice(5, 8).map((cell) => cell.textContent).join('|');
  verify(growthColumns('All working') === '+7.9%|+12.3%|+20.2%' &&
    growthColumns('Retired or semi-retired') === '−1.9%|+10.7%|+8.8%',
    'The growth table separates cash flows and remaining growth');
  const retiredTrack = contributionRows().at(-1);
  verify(parseFloat(retiredTrack.querySelector('.growth-source-saving').style.left) <
    parseFloat(retiredTrack.querySelector('.growth-source-zero').style.left) &&
    retiredTrack.querySelector('.growth-source-residual').style.left === retiredTrack.querySelector('.growth-source-zero').style.left,
    'Retiree spending extends below zero while remaining growth extends above it');
  const initial = count.textContent;
  const combinations = fields.reduce(
    (sets, field) => sets.flatMap((set) => options(field).map((button) => [...set, button])), [[]],
  );
  verify(records.some((row) => row.verified === true), 'Missing archived moderator flair');
  verify(records.some((row) => row.tenure === 'rent' && row.realEstate?.properties >= 2),
    'Primary-home rental can coexist with ownership of other properties');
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
    const henryVerified = buttons.some((button) => button.dataset.v === 'verified');
    verify(select('#henry-wealth-results').hidden === henryVerified &&
      select('#henry-wealth-verification').hidden !== henryVerified &&
      (henryVerified ? !henryPlot.querySelector('svg') : select('#henry-wealth-count').textContent ===
        `${number(matching.filter((r) => r.nw > 0 && r.sp > 0 && !r.liq && !r.plan).length)} r/fatFIRE · ${number(henryPlotPoints.filter(matches).length)} r/HENRYfinance`),
    'HENRYfinance cross-forum plot follows the household filters and respects moderator verification');
    const balances = matching.filter((row) => row.assets);
    const budgets = balances.filter((row) => row.assets.spend);
    const homes = matching.filter((row) => row.primaryHome);
    const properties = matching.flatMap((row) => row.realEstate ? [row.realEstate] : []);
    const propertyValues = properties.filter((row) => row.value != null);
    const tenureCounts = ['own', 'rent', 'other', undefined].map((tenure) =>
      matching.filter((row) => row.tenure === tenure).length);
    const expected = active
      ? `${number(matching.length)} of ${number(records.length)} match`
      : `All ${number(records.length)} households`;
    verify(count.textContent.startsWith(expected), 'Filtered household total');
    verify(pairedCount.textContent.startsWith(`${number(matching.filter(paired).length)} selected households give net worth and spend`),
      'Filtered paired total');
    verify(highestRows().every((row, index) => {
      const spenders = matching.filter((r) => r.sp >= [500, 750, 1000][index]);
      return row.cells[1].textContent === number(spenders.length) &&
        row.cells[2].textContent === number(spenders.filter((r) => !r.plan).length);
    }) && highestCases.textContent === fixedHighestCases, 'High spending counts follow filters and the examples stay fixed');
    const highWealth = matching.filter((r) => r.nw >= 5);
    verify(ultraSample().textContent === `${number(highWealth.filter((r) => r.sp > 0).length)} of ${number(highWealth.length)} report spending` &&
      ultraBenchmark.textContent === fixedUltraBenchmark, 'High-net-worth sample follows filters and its national benchmark stays fixed');
    verify(select('#tenure-coverage').textContent ===
      `${number(matching.length - tenureCounts[3])} of ${number(matching.length)} with tenure reported`, 'Filtered tenure coverage');
    const tableTenure = [...document.querySelectorAll('#tenure-table tbody tr')].filter((row) => row.cells.length === 6)
      .reduce((totals, row) => totals.map((sum, i) => sum + Number(row.cells[i + 1].textContent.replaceAll(',', ''))), [0, 0, 0, 0]);
    verify(tableTenure.every((total, i) => total === tenureCounts[i]), 'Tenure rows preserve all four classifications and sum to the filtered population');
    verify(ledgerBadge('k-wr').getAttribute('aria-label') === 'Follows filters' &&
      scopeDetail(ledgerBadge('k-wr')).includes(`${number(matching.filter(paired).length)} household`) &&
      summaryFinding.textContent === originalFinding && homeCosts.textContent === fixedHomeCosts &&
      trajectories.textContent === fixedTrajectories && spendingTrajectories.textContent === fixedSpendingTrajectories &&
      retiredSpending.textContent === fixedRetiredSpending && mistakes.textContent === fixedMistakes && henry.textContent === fixedHenry &&
      usBenchmark.textContent === fixedUsBenchmark,
      'Live sample details change with filters while fixed findings and sourced examples stay stable');
    verify(!/NaN|Infinity/.test(select('#c-fit').textContent), 'Invalid comparison estimate');
    verify(select('#asset-n').textContent === number(balances.length), 'Filtered balance-sheet total');
    verify(select('#asset-budget-count').textContent === `${number(budgets.length)} with actual spending`, 'Filtered balance-sheet spending total');
    const breakEvenRows = [...document.querySelectorAll('#break-even-table tbody tr')];
    verify(breakEvenRows.length === 4 && breakEvenRows.every((row) => {
      const rate = parseInt(row.cells[0].textContent, 10);
      const covered = budgets.filter(({ assets }) => assets.spend / (10 * assets.investable) <= rate).length;
      return row.cells[2].firstChild.textContent === `${number(covered)} of ${number(budgets.length)}` &&
        Boolean(row.cells[2].querySelector('small')) === (budgets.length >= 5);
    }), 'Break-even rate counts use the selected matched household budgets');
    const workers = window.DECOMP.filter((row) => row.work === 'working' && row.s > 0 && matches(row));
    verify(select('#growth-spending-coverage').hidden === (workers.length < 5) &&
      (workers.length < 5 || select('#growth-spending-result').textContent.includes(
        `In ${number(workers.filter((row) => row.g > row.s).length)} of ${number(workers.length)} working-household intervals`)),
    'Remaining growth above spending uses the selected working-household intervals');
    const growthWithValues = growthRows().filter((row) => row.cells.length > 1 && Number(row.cells[1].textContent) >= 5);
    const tracks = contributionRows();
    verify(tracks.length === growthWithValues.length && tracks.every((track, index) =>
      track.querySelector('.growth-source-saving').title.endsWith(growthWithValues[index].cells[5].textContent) &&
      track.querySelector('.growth-source-residual').title.endsWith(growthWithValues[index].cells[6].textContent) &&
      track.nextElementSibling.textContent === growthWithValues[index].cells[7].textContent),
    'The growth bars and table use the same contributions for every filter');
    const headroomBudgets = matching.flatMap((r) => {
      if (r.plan) return [];
      if (r.assets?.spend) return [[r.assets.investable, r.assets.spend]];
      return r.liq && r.nw > 0 && r.sp > 0 ? [[r.nw, r.sp]] : [];
    });
    const headroomLarge = headroomBudgets.filter(([balance]) => balance >= 10);
    const headroomRows = [...document.querySelectorAll('#spending-headroom-table tbody tr')];
    verify(headroomRows.length === 3 && headroomRows.every((row) => {
      const rate = parseFloat(row.cells[0].textContent);
      return [headroomBudgets, headroomLarge].every((group, i) => {
        const below = group.filter(([balance, spend]) => spend < 10 * rate * balance).length;
        return row.cells[i + 2].firstChild.textContent === (group.length ? `${number(below)} of ${number(group.length)}` : '–');
      });
    }) && select('#spending-headroom-median').hidden === (headroomLarge.length < 5),
    'Spending headroom includes actual liquid-net-worth reports, counts strict headroom, and follows household filters');
    for (const chart of ['#asset-spending-total', '#asset-spending-investable']) {
      verify(document.querySelectorAll(chart + ' [data-survey-point]').length === budgets.length, 'Both spending plots use the matched budgets');
      if (budgets.length < 25) verify(!select(chart + ' [data-regression-fit]'), 'Small matched-budget fits are suppressed');
    }
    const incomePairs = matching.filter((row) => paired(row) && row.inc > 0);
    verify(document.querySelectorAll('#spending-map [data-survey-point]').length === incomePairs.length, 'Joint spending plot uses all three figures');
    if (incomePairs.length < 40) verify(!select('#spending-map [data-spending-contour]'), 'Small joint-model fits are suppressed');
    verify(select('#estate-n').textContent === number(properties.length) &&
      select('#estate-multiple').textContent === number(properties.filter((row) => row.properties >= 2).length), 'Filtered property ownership counts');
    verify(document.querySelectorAll('#estate-chart [data-survey-point]').length === propertyValues.length, 'Property chart uses the reviewed gross values');
    const estateTableCount = [...document.querySelectorAll('#estate-value-table tbody th + td')]
      .reduce((total, cell) => total + Number(cell.textContent), 0);
    verify(select('#estate-valued').textContent === number(propertyValues.length) && estateTableCount === propertyValues.length,
      'Gross property counts agree in the ledger, chart and value table');
    const pairedProperties = matching.filter((r) => r.realEstate?.value >= r.primaryHome?.value);
    const pairedWealthNote = select('#estate-wealth-pair');
    const highPairs = pairedProperties.filter((r) => r.realEstate.total >= 20);
    const pairedBands = [
      ['below $20M', pairedProperties.filter((r) => r.realEstate.total < 20).length],
      ['at $20M and above', highPairs.length],
    ];
    verify(pairedWealthNote.hidden === pairedBands.every(([, n]) => n < 5) &&
      (pairedWealthNote.hidden || pairedBands.every(([label, n]) =>
        n < 5 ? !pairedWealthNote.textContent.includes(label) : pairedWealthNote.textContent.includes(`${label} (n = ${n})`))),
    'Paired property-value comparisons follow filters and suppress small wealth groups');
    if (highPairs.length >= 5) {
      const highHomeCount = matching.filter((r) => r.primaryHome && (r.realEstate?.total ?? r.primaryHome.total) >= 20).length;
      const multipleCount = highPairs.filter((r) => r.realEstate.properties >= 2).length;
      verify(pairedWealthNote.textContent.includes(`Of ${number(highHomeCount)} households at $20M and above`) &&
        pairedWealthNote.textContent.includes(`${number(multipleCount)} of those reported more than one property`),
      'High-wealth property coverage describes the filtered primary-home and paired samples');
    }
    const assetTableCount = [...document.querySelectorAll('#asset-table tbody th + td')]
      .reduce((total, cell) => total + Number(cell.textContent), 0);
    verify(assetTableCount === balances.length, 'Balance-sheet rows sum to the selected total');
    verify((select('#asset-spend-investable').textContent === '–') === (budgets.length < 5), 'Small spending groups are suppressed');
    verify(select('#home-n').textContent === number(homes.length), 'Filtered primary-home total');
    verify(scopeDetail(ledgerBadge('home-median')).includes(`${number(homes.length)} household`), 'Property summary shows its own filtered sample size');
    const homeTableCount = [...document.querySelectorAll('#home-table tbody th + td')]
      .reduce((total, cell) => total + Number(cell.textContent), 0);
    verify(homeTableCount === homes.length, 'Primary-home rows sum to the selected total');
    verify((select('#home-median').textContent === '–') === (homes.length < 5), 'Small primary-home groups are suppressed');
    if (homes.length < 20) {
      verify(select('#home-fit').hidden && !select('#home-chart [data-regression-fit]'), 'Small primary-home fits are suppressed');
    }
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
  verify(select('#home-chart [data-survey-point]') && !select('#home-fit').hidden, 'Clear filters restores the primary-home exhibit');
  verify(!select('#chubby-results').hidden && select('#chubby-verification').hidden, 'Clear filters restores the forum comparison');
  verify(fields.every((field) => options(field)[0].getAttribute('aria-pressed') === 'true'), 'Clear filters restores the buttons');
  verify(document.querySelectorAll('#asset-spending-total [data-regression-fit], #asset-spending-investable [data-regression-fit]').length === 2 &&
    select('#asset-fit').textContent.includes('held out of its own prediction'), 'Matched regressions and held-out errors are shown');
  verify(document.querySelectorAll('#spending-map [data-spending-contour]').length >= 2, 'The joint spending fit renders contours');
  verify(!select('#spending-map .personal-contour'), 'Personal contour is absent before comparison');
  const statTip = select('.stat-tip');
  ledgerBadge('k-wr').focus();
  verify(!statTip.hidden && statTip.textContent === scopeDetail(ledgerBadge('k-wr')), 'A keyboard-focused figure opens its sample details');
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
  verify(statTip.hidden, 'Escape dismisses the sample details');
  quotedBadge.click();
  verify(!statTip.hidden && statTip.textContent === scopeDetail(quotedBadge), 'Clicking a fixed figure opens its source details');
  quotedBadge.click();
  verify(statTip.hidden, 'Clicking the label again dismisses its details');

  const chart = (name) => select(`[data-chart="${name}"]`);
  const pickView = (name, mode) => {
    const group = chart(name);
    const button = group.querySelector(`button[data-view-choice="${mode}"]`);
    button.click();
    const panes = [...group.querySelectorAll(":scope > [data-chart-view]")].filter((node) => !node.hidden);
    verify(panes.length === 1 && panes[0].dataset.chartView === mode, `One ${name} view is visible`);
    verify(button.getAttribute("aria-pressed") === "true" && button.getAttribute("aria-controls") === panes[0].id, `The ${name} view control is announced`);
    return panes[0];
  };
  const samples = {
    spending: records.filter(paired).length,
    income: records.filter((r) => paired(r) && r.inc > 0).length,
    growth: window.PANEL.length,
    chubby: records.filter(paired).length + window.CHUBBY.length,
    age: records.filter((r) => r.nw > 0 && r.age >= 18 && r.age <= 90).length,
    assets: records.filter((r) => r.assets).length,
    home: records.filter((r) => r.primaryHome).length,
    estate: records.filter((r) => r.realEstate?.value != null).length,
    'age-pay': records.filter((r) => r.age >= 18 && r.age <= 90 && r.work === 'working' && r.inc > 0).length,
    'ultra-spending': records.filter((r) => r.nw >= 5 && r.sp > 0).length,
  };
  const expectedFits = { spending: 1, income: 1, chubby: 2, age: 1, home: 1, estate: 1 };
  const sourceUrls = new Set(records.flatMap(({ url, incomeSource }) => incomeSource ? [url, incomeSource] : [url]));
  const verifyPointSources = (plot, expected) => {
    const links = [...plot.querySelectorAll('[data-point-source]')];
    verify(links.length === expected && links.every((link) => sourceUrls.has(link.getAttribute('href')) &&
      link.getAttribute('target') === '_blank' && link.getAttribute('rel') === 'noopener' &&
      link.querySelector('[data-survey-point]')), 'Dots link to their public survey sources');
    verify(links.filter((link) => link.getAttribute('tabindex') === '0').length === (expected ? 1 : 0),
      'Source links use one tab stop per plot');
  };
  for (const [name, n] of Object.entries(samples)) {
    const group = chart(name);
    for (const mode of ["points", "bands", "table"]) {
      const pane = pickView(name, mode);
      verify(Number(group.querySelector("[data-chart-sample]").dataset.count) === n, `${name} keeps the same sample in ${mode}`);
      verify(group.querySelector('.chart-view-meta [data-stat-kind="live"]'), `${name} labels the filtering scope of its views`);
      if (mode === "points") {
        verify(pane.querySelectorAll('[data-survey-point]').length === n, `${name} plots every eligible observation`);
        const sourceCount = { growth: 0, chubby: samples.spending, 'ultra-spending': n - 4 }[name] ?? n;
        verifyPointSources(pane, sourceCount);
        const fits = [...pane.querySelectorAll('[data-regression-fit]')];
        verify(fits.length === (expectedFits[name] ?? 0), `${name} shows the report's fitted relationships`);
        verify(fits.every((line) => line.getTotalLength() > 0 && !/NaN|Infinity/.test(line.getAttribute('d'))),
          `${name} regression paths have valid coordinates`);
        verify(pane.querySelectorAll('.regression-legend .legend-item').length === fits.length, `${name} labels every fit`);
        if (name === 'income') verify(pane.querySelector('.regression-legend').textContent.includes('net worth (sample median)'), 'Income fit identifies fixed net worth');
        if (name === 'age') verify(pane.querySelector('.regression-legend').textContent.includes('median across bands'), 'Age fit identifies fixed working-household income');
      }
      if (mode === "table") verify(pane.querySelector("table tbody").childElementCount > 0, `${name} has its band table`);
    }
    pickView(name, group.dataset.defaultView);
  }
  const ultraScreen = select('#ultra-reported-only');
  ultraScreen.click();
  const screenedTop = ultraRows().at(-1);
  verify(screenedTop.cells[1].textContent.startsWith('7 of ') && screenedTop.cells[2].textContent === '$638K' &&
    scopeDetail(ultra.querySelector('.chart-view-meta .stat-badge')).includes('liquid-only wealth are excluded'),
    'The high-net-worth screen excludes flagged plans and liquid-only wealth across views');
  ultraScreen.click();
  verifyPointSources(select('#spending-map'), samples.income);
  const mapLinks = [...select('#spending-map').querySelectorAll('[data-point-source]')];
  verify(records.filter((r) => paired(r) && r.inc > 0).every((r, i) =>
    mapLinks[i].getAttribute('href') === (r.incomeSource ?? r.url)), 'Income dots open the evidence for the income figure');
  for (const id of ['#asset-spending-total', '#asset-spending-investable']) {
    verifyPointSources(select(id), records.filter((r) => r.assets?.spend).length);
    const clip = select(id + ' clipPath rect').getBBox();
    const labels = [...select(id).querySelectorAll('text.guide-label')];
    verify(labels.map((label) => label.textContent).join(' ') === '1% 2% 4% 8%' && labels.every((label) => {
      const box = label.getBBox();
      const outline = parseFloat(getComputedStyle(label).strokeWidth) / 2;
      return box.x - outline >= clip.x && box.x + box.width + outline <= clip.x + clip.width &&
        box.y - outline >= clip.y && box.y + box.height + outline <= clip.y + clip.height;
    }), 'All four spending-rate labels and their outlines fit inside each wealth plot');
  }
  const [firstSource, secondSource] = select('#scatter').querySelectorAll('[data-point-source]');
  const expectedFirstSource = records.find(paired).url;
  verify(firstSource.getAttribute('href') === expectedFirstSource, 'The spending dot opens its own source');
  firstSource.focus();
  const chartTip = select('.tip:not(.stat-tip)');
  verify(!chartTip.hidden && chartTip.textContent.includes('net worth'), 'Focusing a source link shows the point details');
  firstSource.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
  verify(document.activeElement === secondSource && secondSource.getAttribute('tabindex') === '0' &&
    firstSource.getAttribute('tabindex') === '-1', 'Arrow keys move between source links');
  secondSource.blur();
  verify(chartTip.hidden, 'The point tooltip closes when focus leaves the plot');

  const housingTicks = (name, selector) => [...document.querySelectorAll(`#${name} ${selector}`)]
    .map((node) => node.textContent).join('|');
  const setPropertyUnits = (name, unit) => chart(name).querySelector(`[data-property-unit="${unit}"]`).click();
  const propertyUnits = () => [...document.querySelectorAll('[data-property-unit][aria-pressed="true"]')]
    .map((button) => button.dataset.propertyUnit).join('|');
  verify(propertyUnits() === 'dollars|dollars', 'Both housing exhibits start in dollars');
  verify(housingTicks('home-chart', '.tick') === housingTicks('estate-chart', '.tick'), 'Housing point plots share axes');
  pickView('home', 'bands');
  pickView('estate', 'bands');
  verify(housingTicks('home-ranges', '.asset-scale span') === housingTicks('estate-ranges', '.asset-scale span'),
    'Both housing band charts use the same value scale');
  pickView('home', 'points');
  pickView('estate', 'points');

  const homePairs = records.flatMap((r) => r.primaryHome ? [r.primaryHome] : []);
  const mean = (values) => values.reduce((sum, value) => sum + value, 0) / values.length;
  const logWealth = homePairs.map((r) => Math.log(r.total));
  const logValue = homePairs.map((r) => Math.log(r.value));
  const meanWealth = mean(logWealth), meanValue = mean(logValue);
  const slope = mean(logWealth.map((x, i) => (x - meanWealth) * (logValue[i] - meanValue))) /
    mean(logWealth.map((x) => (x - meanWealth) ** 2));
  const predictedValue = Math.exp(meanValue + slope * (Math.min(...logWealth) - meanWealth));
  const homeDots = [...document.querySelectorAll('#home-chart [data-survey-point]')];
  const second = homePairs.findIndex((r) => r.value !== homePairs[0].value);
  const yAtFirst = Number(homeDots[0].getAttribute('cy'));
  const yPerMillion = (Number(homeDots[second].getAttribute('cy')) - yAtFirst) /
    (homePairs[second].value - homePairs[0].value);
  const initialHomeFit = select('#home-chart [data-regression-fit]').getAttribute('d');
  const [fitX, fitY] = initialHomeFit.slice(1).split('L')[0].split(',').map(Number);
  verify(Math.abs(fitX - Math.min(...homeDots.map((dot) => Number(dot.getAttribute('cx'))))) < 0.01 &&
    Math.abs(fitY - (yAtFirst + (predictedValue - homePairs[0].value) * yPerMillion)) < 0.01,
    'The home curve starts at the fitted value for the lowest observed net worth on linear dollar coordinates');

  setPropertyUnits('estate', 'share');
  const estateTicks = housingTicks('estate-chart', '.tick');
  verify(propertyUnits() === 'share|share' && housingTicks('home-chart', '.tick') === estateTicks &&
    estateTicks.split('|').some((tick) => tick.endsWith('%') && Number(tick.slice(0, -1)) > 100),
    'Both point plots share percentage axes that include leveraged property values');
  const homeShares = homePairs.map((r) => 100 * r.value / r.total);
  const shareDots = [...document.querySelectorAll('#home-chart [data-survey-point]')];
  const otherShare = homeShares.findIndex((share) => share !== homeShares[0]);
  const shareY = Number(shareDots[0].getAttribute('cy'));
  const yPerPoint = (Number(shareDots[otherShare].getAttribute('cy')) - shareY) / (homeShares[otherShare] - homeShares[0]);
  const [, fittedShareY] = select('#home-chart [data-regression-fit]').getAttribute('d').slice(1).split('L')[0].split(',').map(Number);
  verify(Math.abs(fittedShareY - (shareY + (100 * predictedValue / Math.exp(Math.min(...logWealth)) - homeShares[0]) * yPerPoint)) < 0.01,
    'The primary-home regression is converted to a share using net worth at each point');
  for (const [name, table, key] of [['home', 'home-table', 'primaryHome'], ['estate', 'estate-value-table', 'realEstate']]) {
    pickView(name, 'table');
    const wealthBand = [...document.querySelectorAll(`#${table} tbody tr`)].find((row) => row.cells[0].textContent === '$10–20M');
    const shares = records.flatMap((row) => {
      const property = row[key];
      return property?.value != null && property.total >= 10 && property.total < 20 ? [100 * property.value / property.total] : [];
    }).sort((a, b) => a - b);
    const at = (quantile) => {
      const position = quantile * (shares.length - 1);
      const lower = Math.floor(position);
      return (shares[lower] + (position - lower) * (shares[Math.ceil(position)] - shares[lower])).toFixed(0) + '%';
    };
    verify(wealthBand.cells[2].textContent === at(.5) && wealthBand.cells[3].textContent === `${at(.25)}–${at(.75)}` &&
      wealthBand.cells.length === 4, `${name} shows the median and middle half of household shares`);
    pickView(name, 'bands');
  }
  verify(housingTicks('home-ranges', '.asset-scale span') === housingTicks('estate-ranges', '.asset-scale span') &&
    housingTicks('home-ranges', '.asset-scale span').includes('%'), 'The band charts share percentage scales');
  setPropertyUnits('home', 'dollars');
  verify(propertyUnits() === 'dollars|dollars' && !housingTicks('home-ranges', '.asset-scale span').includes('%'),
    'Switching back to dollars preserves both selected views');
  pickView('home', 'points');
  pickView('estate', 'points');

  const form = select('#compare-form');
  const clear = select('#compare-clear');
  const input = (field) => select('#compare-' + field);
  const marker = (chart) => select('#' + chart + ' .compare-range-point') ?? select('#' + chart + ' [data-comparison-marker]');
  const tableMarker = (table) => select('#' + table + ' th .profile-badge');
  const charts = ['nw-hist', 'spend-hist', 'scatter', 'income-ranges', 'age-chart', 'asset-ranges', 'home-chart', 'chubby-chart',
    'spending-map', 'asset-spending-total', 'asset-spending-investable', 'estate-chart'];
  const medianFigures = () => [...document.querySelectorAll('.ledger .fig')].map((node) => node.textContent).join('|');
  const unplotted = medianFigures();
  verify(select('#household-comparison').open && select('#household-estimator').closest('form') === form &&
    form.querySelectorAll('[data-compare="nw"], [data-compare="inc"], [data-compare="age"]').length === 3 &&
    !select('#scenario-form'), 'The expanded comparison panel shares one set of inputs with the estimator');
  verify([...form.querySelectorAll('input, select')].every((field) => !field.name), 'Profile values are absent from form submissions');

  input('nw').value = 'twelve';
  form.requestSubmit();
  verify(!select('#compare-error').hidden && document.activeElement === input('nw'), 'Invalid comparison amount is reported at its input');
  verify(charts.every((chart) => !marker(chart)), 'Invalid figures are never plotted');

  for (const [field, value] of Object.entries({nw: '$14M', sp: '250K', inc: '650,000', age: '47', home: '2.6M', investable: '10M'})) {
    input(field).value = value;
  }
  form.requestSubmit();
  verify(charts.every((chart) => marker(chart)), 'Your household is shown on every matching chart');
  const ownContour = () => select('#spending-map .personal-contour');
  verify(ownContour()?.dataset.spendingContour === '250' && select('#spending-map-legend').textContent.includes('My figures · actual spend ($250K)'),
    'Your entered spending appears as a labeled contour');
  verify(getComputedStyle(ownContour()).stroke === getComputedStyle(marker('spending-map').querySelector('path')).fill,
    'The personal contour and marker use the same color');
  const fittedLabel = marker('spending-map').querySelector('.compare-plot-annotation')?.textContent;
  verify(fittedLabel?.endsWith(' fitted') &&
    select('#spending-map-comparison').textContent.includes('Fitted annual spending is ' + fittedLabel.split(' ')[0]),
    'The joint chart shows the fitted annual spend beside the personal marker');
  const saved = JSON.parse(decodeURIComponent(sessionStorage.getItem('ff-comparison')));
  verify(saved.nw === 14_000_000 && saved.age === 47 && saved.investable === 10_000_000,
    'The locally opened report saves the accepted amounts in tab storage');

  const preview = select('#compare-preview');
  const scenarioStatus = select('#scenario-status');
  const scenarioCards = () => [...document.querySelectorAll('#scenario-results article')];
  const scenarioSpend = () => scenarioCards()[0].querySelector('.scenario-value')?.firstChild.textContent;
  verify(scenarioCards().length === 3 && scenarioStatus.textContent.startsWith('My figures ·'),
    'Saving a profile computes estimates from the same fields used in the charts');
  input('nw').value = '0';
  form.requestSubmit(preview);
  verify(!select('#compare-error').hidden && document.activeElement === input('nw') &&
    select('#scenario-results').hidden, 'The estimator needs positive total net worth and clears stale results');
  input('nw').value = '5M';
  input('inc').value = input('age').value = '';
  form.requestSubmit(preview);
  const actualBudgets = records.filter((r) => r.nw > 0 && r.sp > 0 && !r.plan && !r.liq);
  const scenarioLogWealth = actualBudgets.map((r) => Math.log(r.nw));
  const wealthCenter = mean(scenarioLogWealth);
  const centered = scenarioLogWealth.map((value) => value - wealthCenter);
  const logSpending = actualBudgets.map((r) => Math.log(r.sp));
  const spendingSlope = mean(centered.map((x, i) => x * logSpending[i])) / mean(centered.map((x) => x * x));
  const expected = Math.exp(mean(logSpending) + spendingSlope * (Math.log(5) - wealthCenter));
  verify(scenarioStatus.textContent.startsWith('Preview ·') && scenarioSpend() === `$${Math.round(expected)}K` && scenarioCards().every((card) =>
    card.textContent.includes('Middle 50% range') && card.textContent.includes('held out of its own prediction') &&
    card.querySelector('[data-stat-kind="fixed"]')), 'Net worth alone gives three independently validated estimates with ranges');
  for (const [field, value] of Object.entries({inc: '600K', age: '50', rel: 'couple', kids: 'yes', work: 'working', col: 'VHCOL'})) {
    input(field).value = value;
  }
  form.requestSubmit(preview);
  verify(scenarioCards()[0].textContent.includes('net worth, income, age, household type, children, work status, and cost of living') &&
    scenarioCards()[0].textContent.includes('on the same households') &&
    scenarioCards()[1].textContent.includes('Fit omits household type'),
    'Models use supported household details, disclose sparse inputs by outcome, and compare errors on the same sample');
  const withChildren = scenarioSpend();
  input('kids').value = 'no';
  input('kids').dispatchEvent(new Event('input', { bubbles: true }));
  verify(select('#scenario-results').hidden, 'Editing a scenario hides the previous results');
  form.requestSubmit(preview);
  verify(scenarioSpend() !== withChildren, 'Changing children updates the spending estimate');
  const scenarioText = select('#scenario-results').textContent;
  options('verification').find((button) => button.dataset.v === 'verified').click();
  verify(select('#scenario-results').textContent === scenarioText, 'The estimator uses the full survey regardless of report filters');
  reset.click();
  input('nw').value = '1000B';
  form.requestSubmit(preview);
  verify(scenarioCards().every((card) => !card.querySelector('.scenario-value') && card.textContent.includes('Try a net worth between')) &&
    JSON.parse(decodeURIComponent(sessionStorage.getItem('ff-comparison'))).nw === saved.nw,
    'Unsupported net worth gives sample ranges without changing saved chart figures');

  verify(select('#compare-links').childElementCount === 10 && select('#compare-links [href="#portfolio-break-even"]'),
    'Links target the available comparisons');
  verify(select('#break-even-comparison').textContent.includes('2.50% real return') &&
    tableMarker('break-even-table')?.closest('th').textContent.startsWith('3%') &&
    select('#break-even-table tbody tr:first-child td').textContent === '$12.5M',
  'Break-even comparison shows the exact personal rate, nearest covering scenario and asset target');
  verify(select('#scatter-comparison').textContent.includes('1.8%'), 'Own spending percentage uses the submitted net worth');
  verify(Math.abs(parseFloat(marker('asset-ranges').style.left) - 100 * 10 / 14) < 0.01, 'Own asset share is positioned on the percent axis');
  verify(count.textContent === initial && medianFigures() === unplotted, 'Personal figures leave peer statistics unchanged');
  const wealthEstimateLabel = 'Estimate using net worth only';
  const incomeEstimateLabel = 'Estimate using income only';
  const jointEstimateLabel = 'Estimate using net worth and income';
  const lookupValues = () => [...document.querySelectorAll('.wealth-lookup-card')].map((card) =>
    Object.fromEntries([...card.querySelectorAll('dt')].map((term) => [term.textContent, term.nextElementSibling.innerText])));
  verify(!select('#wealth-lookup').hidden && lookupValues().length === 2 &&
    lookupValues().every((card) => card[wealthEstimateLabel]?.startsWith('$') &&
      card['Middle half of peers'].includes('–') && card['Peers below this profile'].endsWith('%')),
    'Exact net worth shows fitted values, peer ranges and personal ranks');
  verify(lookupValues()[0][jointEstimateLabel] === fittedLabel.split(' ')[0] && !lookupValues()[1][jointEstimateLabel],
    'The labeled joint spending estimate matches the chart annotation and applies to spending');
  verify(lookupValues()[0][incomeEstimateLabel]?.startsWith('$') && !lookupValues()[1][incomeEstimateLabel],
    'Income alone is an additional predictor for spending');
  const peerHeadings = [...document.querySelectorAll('.wealth-lookup-card h5')];
  verify(peerHeadings.length === 2 && peerHeadings.every((heading) =>
    heading.textContent === 'Peer comparison · net worth only' &&
    heading.nextElementSibling.querySelector('dt').textContent === 'Middle half of peers' &&
    hasTrailingMarker(heading.nextElementSibling.lastElementChild)),
    'The peer comparisons are grouped under the wealth-only heading');
  const nearbyHomes = homePairs.filter((r) => r.total >= 14 / 1.5 && r.total <= 14 * 1.5);
  verify(lookupValues()[1]['Nearby peers'] === number(nearbyHomes.length), 'The lookup counts only nearby households');
  verify(marker('ultra-spending-ranges') && tableMarker('ultra-spending-table') && select('#compare-links a[href="#h-ultra-spending"]'),
    'Personal figures appear in the high-net-worth band and table and link to the exhibit');

  const comparisonBands = {
    'band-table': '$10–20M', 'income-table': '$600K–1.2M', 'status-table': '$10–20M',
    'cat-amounts': '$10–20M', 'chubby-table': '$10–20M', 'age-table': '45–49',
    'asset-table': '$10–20M', 'home-table': '$10–20M', 'estate-value-table': '$10–20M', 'estate-table': '$10–20M',
    'tenure-table': '$10–20M',
  };
  for (const [table, label] of Object.entries(comparisonBands)) {
    const badge = tableMarker(table);
    const heading = badge?.closest('th');
    verify(badge?.textContent === 'My figures' && badge.hasAttribute('data-profile-selected') &&
      heading.firstChild.textContent.trim() === label, `The selected profile’s band is marked in ${table}`);
    verify(heading.scope === (table === 'cat-amounts' ? 'col' : 'row'), `Your band is a table header in ${table}`);
  }
  for (const table of ['panel-table', 'decomp-table', 'age-panel-table', 'asset-components']) {
    verify(!tableMarker(table), `Current figures have no comparable row in ${table}`);
  }

  for (const name of ['spending', 'income', 'age', 'assets', 'home', 'estate', 'chubby']) {
    for (const mode of ['points', 'bands', 'table']) {
      const pane = pickView(name, mode);
      if (mode === 'table') {
        verify(!chart(name).querySelector('.compare-note').hidden, `${name} shows your figures alongside the table`);
      } else {
        verify(pane.querySelector('[data-comparison-marker]'), `${name} keeps your marker in ${mode}`);
      }
    }
    pickView(name, chart(name).dataset.defaultView);
  }

  const ageBandButtons = [...document.querySelectorAll('[data-age-income-band]')];
  const ageCount = () => Number(chart('age').querySelector('[data-chart-sample]').dataset.count);
  const ageDots = () => document.querySelectorAll('#age-chart [data-survey-point]').length;
  const tableCount = (id) => [...document.querySelectorAll(`#${id} tbody th + td`)]
    .reduce((total, cell) => total + Number(cell.textContent.replaceAll(',', '')), 0);
  const eligibleAge = records.filter((r) => r.nw > 0 && r.age >= 18 && r.age <= 90);
  const omittedAge = eligibleAge.filter((r) => r.inc >= 600 && r.inc < 1200).length;
  verify(ageBandButtons.length === 5 && ageBandButtons.every((button) => button.getAttribute('aria-pressed') === 'true'),
    'All five income bands start enabled');
  ageBandButtons[2].click();
  verify(ageBandButtons[2].getAttribute('aria-pressed') === 'false' && omittedAge > 0 &&
    ageCount() === samples.age - omittedAge && ageDots() === ageCount() && marker('age-chart'),
    'Toggling the personal income band removes only eligible survey dots in that band');
  verify(count.textContent === initial && medianFigures() === unplotted, 'Age income selection applies only to its views');
  verify(scopeDetail(chart('age').querySelector('.chart-view-meta .stat-badge')).includes(`${number(ageCount())} households`) &&
    scopeDetail(ledgerBadge('a-gr')).includes('working with age, income and net worth'), 'Age chart and regression use their own sample details');
  pickView('age', 'bands');
  verify(ageCount() === samples.age - omittedAge && marker('age-ranges'), 'Age bands use the selected peers');
  pickView('age', 'table');
  verify(tableCount('age-table') === ageCount() && tableMarker('age-table'), 'Age table uses the selected peers');
  ageBandButtons.filter((button) => button.getAttribute('aria-pressed') === 'true').forEach((button) => button.click());
  verify(ageCount() === 0 && tableCount('age-table') === 0 && tableMarker('age-table'), 'The age table keeps your band when no peers match');
  [...document.querySelectorAll('#age-income-filters button')].find((button) => button.textContent === 'Show all').click();
  pickView('age', 'points');
  verify(ageCount() === samples.age && ageDots() === samples.age, 'Show all restores the age plot');

  options('col').find((button) => button.dataset.v === 'VHCOL').click();
  verify(count.textContent.startsWith('468 of 2,189') && charts.every((chart) => marker(chart)), 'Changing the peer group keeps the comparison');
  const filteredHomeFit = select('#home-chart [data-regression-fit]')?.getAttribute('d');
  verify(filteredHomeFit && filteredHomeFit !== initialHomeFit, 'Changing filters updates the home regression');
  reset.click();
  verify(count.textContent === initial && charts.every((chart) => marker(chart)), 'Clearing filters leaves the comparison visible');
  pickView('home', 'bands');
  setPropertyUnits('estate', 'share');
  verify(marker('home-ranges')?.title === 'My figures · 19%' && marker('estate-chart')?.dataset.comparisonGuide === 'net-worth',
    'Personal comparison uses the entered primary-home share and the estate guide uses net worth alone');
  options('col').find((button) => button.dataset.v === 'VHCOL').click();
  verify(!select('#view-home-bands').hidden && marker('home-ranges')?.title === 'My figures · 19%' && propertyUnits() === 'share|share',
    'Filtering preserves the selected units, view and comparison');
  reset.click();
  setPropertyUnits('home', 'dollars');
  pickView('home', 'points');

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
  verify(!select('[data-comparison-marker]') && select('#compare-links').hidden &&
    select('#wealth-lookup').hidden && !sessionStorage.getItem('ff-comparison') && medianFigures() === unplotted,
    'Clearing figures removes comparisons from every view and preserves survey metrics');
  input('inc').value = '0';
  form.requestSubmit();
  verify(!select('#income-comparison').hidden && select('#income-comparison-note').textContent.includes('$0'), 'Income alone shows a comparison, including zero income');
  verify(charts.filter((chart) => chart !== 'income-ranges').every((chart) => !marker(chart)) &&
    marker('income-ranges').matches('.profile-badge'), 'Income alone marks the band without plotting a spending point');
  clear.click();
  input('inc').value = '800K';
  form.requestSubmit();
  verify(select('#wealth-lookup-title').textContent === 'At selected income' && lookupValues().length === 1 &&
    lookupValues()[0][incomeEstimateLabel]?.startsWith('$') && !lookupValues()[0][wealthEstimateLabel] &&
    !select('.wealth-lookup-card h5'), 'Income-only inputs show the income estimate without a wealth-based peer comparison');
  clear.click();
  input('nw').value = '-50K';
  input('sp').value = '10K';
  form.requestSubmit();
  verify(marker('nw-hist') && marker('spend-hist') && !marker('scatter'), 'Negative net worth appears in a band while log plots use positive figures');
  verify(select('#break-even-table tbody tr:first-child td').textContent === '$500K' &&
    !tableMarker('break-even-table'), 'Spending alone gives asset targets without a personal return marker');
  clear.click();

  input('nw').value = '14M';
  form.requestSubmit();
  verify(lookupValues().every((card) => card[wealthEstimateLabel]?.startsWith('$') &&
    card['Peers below this profile'] === '–' && !card[jointEstimateLabel] && !card[incomeEstimateLabel]),
    'Net worth alone shows the wealth-only estimates');
  const guide = marker('home-chart');
  const line = guide?.querySelector('line');
  verify(guide?.dataset.comparisonGuide === 'net-worth' && line.getAttribute('x1') === line.getAttribute('x2') &&
    !guide.querySelector('path') && guide.getAttribute('aria-label').includes('$14,000,000'),
    'Net worth alone draws a labeled vertical guide on the home scatterplot');
  const xGuide = line.getAttribute('x1');
  verify(tableMarker('home-table') && select('#compare-links a[href="#h-primary-home"]') && tableCount('home-table') === samples.home,
    'Net worth alone marks the home table and enables its shortcut without adding an observation');
  pickView('home', 'bands');
  verify(marker('home-ranges')?.matches('.hb-label .profile-badge'), 'Net worth alone marks the wealth band without plotting a home value');
  pickView('home', 'points');
  input('home').value = '0';
  form.requestSubmit();
  const [, pointX] = marker('home-chart').querySelector('path').getAttribute('d').split(' ');
  verify(!select('#home-chart [data-comparison-guide]') && pointX === xGuide, 'Explicitly entering zero home value plots a point at the same net worth');
  verify(marker('estate-chart')?.dataset.comparisonGuide === 'net-worth', 'Primary-home value leaves the total property value guide at net worth alone');
  pickView('estate', 'bands');
  verify(marker('estate-ranges')?.matches('.hb-label .profile-badge'), 'The property band chart marks net worth without treating home value as total property');
  pickView('estate', 'points');
  clear.click();

  input('sp').value = '200K';
  form.requestSubmit();
  verify(ownContour()?.dataset.spendingContour === '200' && !marker('spending-map') &&
    document.querySelectorAll('#spending-map [data-spending-contour="200"]').length === 1,
    'Spending alone draws one personal contour even when it matches a standard level');
  input('sp').value = '10M';
  form.requestSubmit();
  verify(!ownContour() && select('#spending-map-fit').textContent.includes('outside the fitted contours'),
    'The chart describes an entered spending level beyond the observed combinations');
  verify(tableMarker('highest-spending-counts')?.closest('th').textContent.startsWith('$1M') &&
    select('#compare-links a[href="#highest-spending"]'), 'Personal spending marks the highest threshold reached and links to it');
  clear.click();
  verify(!ownContour() && !select('#spending-map-legend').textContent.includes('actual spend ('), 'Clearing figures removes the personal contour and legend');

  input('nw').value = '14M';
  input('inc').value = '1B';
  form.requestSubmit();
  verify(lookupValues()[0][jointEstimateLabel] === '–' && lookupValues()[0][incomeEstimateLabel] === '–' &&
    !marker('spending-map').querySelector('.compare-plot-annotation') &&
    select('#wealth-lookup-status').textContent.includes('selected sample’s observed range'),
    'Both estimates respect the observed combinations when income is far outside the sample');
  clear.click();

  const picker = select('#compare-profile');
  const showAllProfiles = select('#compare-all');
  const saveNamed = (name, fields) => {
    picker.value = '';
    picker.dispatchEvent(new Event('change'));
    select('#compare-profile-name').value = name;
    for (const [field, value] of Object.entries(fields)) input(field).value = value;
    form.requestSubmit();
    return picker.value;
  };
  const before = saveNamed('Before', {nw: '7.25M', sp: '240K', inc: '700K', age: '45', home: '2M', investable: '5M',
    rel: 'couple', kids: 'yes', work: 'working', col: 'VHCOL'});
  const beforeEstimate = scenarioSpend();
  const after = saveNamed('After', {nw: '25M', sp: '400K', inc: '1.5M', age: '55', investable: '16M',
    rel: 'single', kids: 'no', work: 'retired', col: 'HCOL'});
  const named = (id, profile) => select(`#${id} [data-profile-id="${profile}"]`);
  const selected = (node) => node?.hasAttribute('data-profile-selected') === true;
  verify(!showAllProfiles.checked && !named('scatter', before) && selected(named('scatter', after)),
    'Only the named selected profile appears by default');
  showAllProfiles.click();
  verify(named('scatter', before)?.querySelector('text').textContent === 'Before' &&
    named('scatter', after)?.querySelector('text').textContent === 'After' &&
    !selected(named('scatter', before)) && selected(named('scatter', after)) &&
    !select('#compare-legend').hidden,
    'Show all overlays named points and identifies the selected profile');
  verify(named('home-chart', before)?.querySelector('path') &&
    named('home-chart', after)?.dataset.comparisonGuide === 'net-worth' &&
    named('estate-chart', before)?.dataset.comparisonGuide === 'net-worth' &&
    named('estate-chart', after)?.dataset.comparisonGuide === 'net-worth',
    'Profiles without home values get independent net-worth guides');
  for (const chartId of ['spending-map', 'age-chart', 'asset-spending-total', 'asset-spending-investable', 'nw-hist', 'spend-hist']) {
    verify(named(chartId, before) && named(chartId, after), `Both profiles appear in ${chartId}`);
  }
  pickView('spending', 'bands');
  verify(select(`#spending-ranges .compare-range-point[data-profile-id="${before}"]`)?.title === 'Before · $240K' &&
    selected(select(`#spending-ranges .compare-range-point[data-profile-id="${after}"]`)),
    'Both profile values remain visible in Bands');
  pickView('spending', 'table');
  verify(named('band-table', before)?.closest('th').firstChild.textContent === '$5–10M' &&
    named('band-table', after)?.closest('th').firstChild.textContent === '$20–50M',
    'Both names appear in their own Table rows');
  verify(count.textContent === initial && medianFigures() === unplotted, 'Showing all profiles preserves survey statistics');
  pickView('spending', 'points');
  picker.value = before;
  picker.dispatchEvent(new Event('change'));
  verify(selected(named('scatter', before)) && !selected(named('scatter', after)) &&
    select('#wealth-lookup-note').textContent.startsWith('Before ·'),
    'Switching profiles moves the selection and updates the personalized estimates');
  const storageKey = [...Array(sessionStorage.length)].map((_, i) => sessionStorage.key(i))
    .find((key) => key.startsWith('ff-comparison-profiles:'));
  const storedProfiles = JSON.parse(sessionStorage.getItem(storageKey));
  verify(storedProfiles.showAll === true, 'Show all is saved with the profiles');
  const beforeDetails = storedProfiles.profiles.find(({ id }) => id === before).household;
  const afterDetails = storedProfiles.profiles.find(({ id }) => id === after).household;
  verify(input('rel').value === 'couple' && input('kids').value === 'yes' && input('work').value === 'working' &&
    input('col').value === 'VHCOL' && beforeDetails.rel === 'couple' && beforeDetails.kids === 'yes' &&
    beforeDetails.work === 'working' && beforeDetails.col === 'VHCOL' && afterDetails.kids === 'no' &&
    scenarioStatus.textContent.startsWith('Before ·') && scenarioSpend() === beforeEstimate,
    'Switching profiles restores saved household details and their estimator result');
  const activeFigures = JSON.parse(decodeURIComponent(sessionStorage.getItem('ff-comparison')));
  verify(activeFigures.nw === 7_250_000 && !('kids' in activeFigures) && !('rel' in activeFigures),
    'Household details are stored with named profiles and stay out of the selected-figures cookie');
  showAllProfiles.click();
  verify(named('scatter', before) && !named('scatter', after), 'Turning off Show all keeps only the selected profile');
  clear.click();
  verify(!select('[data-comparison-marker]') && !input('kids').value && select('#scenario-results').hidden &&
    JSON.parse(sessionStorage.getItem(storageKey)).profiles.some(({ id }) => id === after),
    'Clear comparison hides markers while retaining the saved profiles');

  const toolbar = select('#report-toolbar');
  verify(count.closest('.filter-controls')?.closest('#report-toolbar') === toolbar &&
    getComputedStyle(toolbar).position === 'sticky' && !toolbar.querySelector('.contents-link'),
    'The sticky filter bar contains the match count and filter controls');
  const exhibitHeadings = [...document.querySelectorAll('.report-exhibit > .exhibit-heading')];
  verify(exhibitHeadings.length === 15, 'Every exhibit uses its own sticky heading');
  const numberedEntries = [...document.querySelectorAll('#report-contents a')].filter((link) => /^\d+$/.test(link.querySelector('.tn').textContent));
  verify(numberedEntries.length === exhibitHeadings.length && numberedEntries.every((link, index) =>
    link.hash === '#' + exhibitHeadings[index].parentElement.id &&
    Number(link.querySelector('.tn').textContent) === index + 1 &&
    exhibitHeadings[index].querySelector('.eyebrow').textContent === 'Exhibit ' + (index + 1)),
    'The contents and sticky exhibit numbers are consecutive and match the report order');
  verify(numberedEntries.slice(-6).map((link) => link.hash).join('|') ===
    '#h-primary-home|#housing-tenure|#h-real-estate|#h-investable|#h-ultra-spending|#h-mistakes',
    'The mistakes exhibit follows the high-net-worth exhibit');
  const sectionLinks = [...document.querySelectorAll('section > .exhibit-heading > .contents-link')];
  verify(sectionLinks.length === 17 && sectionLinks.every((link) => link.hash === '#report-contents'),
    'Contents is available in every exhibit, Summary and Method');
  for (const id of ['#h-age', '#h-primary-home', '#housing-tenure', '#h-real-estate', '#h-investable', '#h-ultra-spending', '#h-mistakes']) {
    const section = select(id);
    const heading = section.querySelector('.exhibit-heading');
    window.scrollTo(0, section.getBoundingClientRect().top + window.scrollY + 48);
    verify(heading.classList.contains('sec-head') && heading.querySelector('.contents-link') &&
      heading.querySelector('h2').id === section.getAttribute('aria-labelledby') &&
      Math.abs(heading.getBoundingClientRect().top - toolbar.getBoundingClientRect().bottom) < 1,
      'The exhibit’s own number, title and Contents link sit under the sticky toolbar');
  }
  select('#h-method').scrollIntoView();
  verify(mistakes.querySelector('.exhibit-heading').getBoundingClientRect().bottom <
    toolbar.getBoundingClientRect().bottom, 'The last sticky heading leaves with its exhibit');
}

const reportPath = new URL('../public/index.html', import.meta.url);
const html = readFileSync(reportPath, 'utf-8').replace(/<link rel="[^"]+" href="https:\/\/fonts\.[^"]+"[^>]*>\n/g, '');
const working = mkdtempSync(join(tmpdir(), 'fatfire-smoke-'));
try {
  const path = join(working, 'index.html');
  const test = `<script>try { (${testPage.toString()})(); document.body.dataset.smoke = 'passed'; }
  catch (error) { document.body.dataset.smoke = error.message; }</script>`;
  writeFileSync(path, html.replace('</body>', () => `${test}\n</body>`));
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
  console.log('Report rendered. All 270 filter combinations, ten exhibit view switches, regression fits, the household estimator, household comparisons, and sticky header checks passed.');
} finally {
  rmSync(working, { recursive: true, force: true });
}
