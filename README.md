# FatFIRE Spending Survey

An informal survey of what members of [r/fatFIRE](https://www.reddit.com/r/fatFIRE/) say they are worth, what they spend each year, and where the money goes: <https://matthewlloyd.github.io/fatfire-spending-survey/>

The page covers:

- the distribution of net worth and annual spend;
- how spending scales with net worth (typical spend at $5M, $10M, $20M and beyond) and how income changes it;
- spending categories such as housing, travel and kids, how their shares shift with net worth, and what the highest spenders report buying;
- the net worth at which people report business class, second homes, household staff, private schools, private aviation and boats;
- how net worth changed for 273 people who reported it more than once, years apart, compared with the S&P 500 over the same dates;
- how spending compares with households from the neighbouring r/ChubbyFIRE forum at the same net worth;
- how net worth and income vary with age, and how posters compare with the *Millionaire Next Door* benchmark;
- how much of reported net worth is investable and how total and investable wealth predict spending on the same household budgets;
- how reported primary-home market values and documented ownership and renting vary by total net worth;
- what households disclose about additional homes, residential rentals, and total residential property value and mortgage debt;
- how spending varies at $20M–$50M and $50M+, with first-person accounts and a U.S. comparison;
- what forum posters would do differently in investing, spending, work and retirement, with source-linked cases.

Charts, tables and summary figures can be filtered by household, kids, work status, cost of living and archived r/fatFIRE moderator verification. The sticky filter bar identifies the filled dot for figures that follow filters and the hollow dot for fixed figures. Hover, focus or tap a dot for sample or source details. The verification filter uses explicit evidence on source posts and comments. Spending and other survey figures are self-reported.

**Compare your household** opens by default and shares one form for chart comparisons and estimates. Named profiles store financial figures, age, household type, children, work status, and cost of living. **Save and compare** updates the charts and estimates, and **Preview estimates** runs the model on the current form without saving or changing the plotted profiles. **Show all saved profiles** adds each saved profile to the comparisons when enough figures are available. Filled diamonds mark the selected profile, and outlined diamonds mark the others. The peer estimates and the escape-velocity asset targets use the selected profile. Profiles and display choice stay in browser storage, or in the current tab across refreshes for a local file. The report-scoped cookie retains only the selected profile’s numeric figures for 30 days. **Clear comparison** hides the overlays and keeps the profiles available for later use. Profiles have no effect on survey statistics.

**At selected net worth** reads the spending and primary-home fits at the selected profile's net worth. Entering annual income adds income-only and joint spending estimates, both trained on households that reported all three figures. The labeled peer comparisons use net worth alone. They take peers between two-thirds and one-and-a-half times the entered net worth and scale their observations by the fitted relationship. Estimates stay within the observed ranges and peer ranges require at least ten nearby observations.

**Estimate spending and home values** fits separate regressions of log spending, log primary-home market value, and log total residential property value on household details. It starts with total net worth and adds supported inputs from income, age, household type, children, work status, and cost of living. The report shows the inputs used and omitted for each fit. Fits use complete cases from the full r/fatFIRE survey independently of the report filters. They require at least 25 households and eight per coefficient, at least eight per retained category level, and five matching the chosen category combination. Net worth, income, and age must be within the observed ranges for that combination. The net-worth and income pair must also lie within its observed convex hull on log axes. The tool scales the estimate by the middle half of the held-out reported-to-fitted ratios to show a range. It compares the model’s median absolute percentage error with that of a wealth-only fit on the same records. Five validation folds are interleaved by net worth.

The income exhibit shows fitted spending contours over net worth and income, within the convex hull of the observed pairs on log axes. The matched spending plots in the investable-assets exhibit report the median absolute percentage error when each household is held out of its own prediction.

**How family expenses change as children grow up** gives fixed, source-linked cases across childcare, school, college, and continued support for adult children and parents.

**How households without children spend** compares high spending, lower-cost households, and retirees living on the road. The fixed examples use readable firsthand reports and amounts as quoted. A source audit checks the survey’s “No kids” label among records with at least $5M in total net worth and $300K in recorded spending.

**What changes when one adult runs the household?** follows expenses after divorce or the loss of a partner. The fixed U.S. comparison uses 2025 Consumer Expenditure Surveys means by consumer-unit size.

**How much of the budget can change in a year?** compares the fixed, variable, and discretionary categories in published household ledgers and identifies any changes those households described.

**What it costs to manage wealth** distinguishes the fees households report for portfolio management, advice, accounting, and estate work. The fixed examples use reported dollars and identify when a fee appears in net investment results.

**Which luxuries do people give up after trying them?** follows completed sales, cancellations, and scaled-back arrangements. The source-linked cases identify what people switched to and quote costs when reported.

`data/income_followup.json` stores separately reviewed household income disclosures in 2026 dollars, using the date when both reports were available. The income plots link to the supplemental source when it differs from the survey record.

**The same people, years apart** plots observed net-worth growth, which includes saving. A separate chart and table use consecutive reports to split that change into estimated net cash flow and remaining growth. The remaining change can include portfolio returns, home and business valuations, and unrecorded cash flows.

**How the same households’ spending changed** compares one earlier and later spending estimate per household in October 2026 dollars. `data/spending_trajectories.json` stores fixed review totals and pairs with both sources publicly readable at the time of review. The chart opens the later report, and its source table links both reports. The private review's `analyze_pairs.py --report-data` export reproduces this input.

**What did moving somewhere cheaper save?** gives fixed, source-linked reports of spending and individual bills before and after a move. It lists home prices and initial repairs separately from recurring expenses.

**How spending changed after a windfall** gives source-linked cases after business sales, an IPO and an inheritance. The fixed exhibit uses reported dollars and labels annual rates, one-time outlays and spending plans.

**What happens to spending when pay falls?** documents post-layoff budgets, lower-paying work and household cash flow once a salary ends. It distinguishes actual outlays from reported rates and plans.

**How households worth $20M and up spend** includes $5M–$20M comparison bands. Its views follow the report filters and can exclude flagged plans and liquid-only balances. The source audit, firsthand accounts and weighted 2025 Survey of Consumer Finances comparison are fixed.

**Escape velocity** uses actual annual spending divided by investable assets to compare the break-even real return across households. The rate scenarios and personal asset targets show the one-year arithmetic. The repeat-poster exhibit shows how often the remaining change in net worth exceeded spending across reporting intervals for working households.

**How much more could people spend?** uses reviewed investable balances and explicitly liquid net worth paired with actual spending. The table follows the report filters. `data/retired_spending_check.json` records a separate review of retirement accounts, with original dollar amounts and source links. The published counts from that review are fixed under the filters.

**What pays the bills after retirement?** gives fixed, source-linked spending and cash-flow cases. It distinguishes portfolio cash, rent, pensions, and any earnings that continued after leaving a job.

**What healthcare costs after leaving work** traces changes in U.S. coverage and distinguishes actual premiums, renewal quotes, subsidy repayments, and separate health expenses.

**When people actually stopped working** uses the archive screen and source-linked case timelines in `data/retirement_trajectories.json`. A candidate has a working report followed by a retired report in the same history. The selected exit accounts identify when people actually stopped and whether a spouse kept working where reported. The cases use dollars as originally quoted and stay fixed under the filters.

The retirement-budget examples show how selected households’ plans compared with their own later spending. They identify full-year totals, partial-year checks, and reported spending rates and stay fixed under the filters.

**What changes in the second decade of retirement?** uses firsthand follow-ups on travel, baseline expenses, one-time purchases, and what pays the bills after about a decade.

The retirement follow-up reviewed the underlying reports for the 15 histories flagged as working or semi-retired after a retired label and the 33 working-to-retired candidates. The screen can also pick up ongoing consulting, earnings from a spouse, and inconsistent labels. The case timelines compare same-period spending or a stated budget with liquid assets where available, and identify when the person reported actually leaving.

The two-variable exhibits offer Points, Bands and Table views for the same set of eligible households. Points show each observation and any regression fit for the plotted relationship. The legend names any variables held fixed. Bands show the median and middle half of observed values, and Table gives exact figures and counts. Views share the wealth bands where net worth is the grouping variable and keep the reader's comparison figures when switching. The age exhibit lets readers toggle income bands across all three views.

Select a dot with a source link to open the original Reddit post or comment in a new tab. With a keyboard, tab to the plot, use the arrow keys to browse dots, and press Enter to open the focused source.

## Data

The survey draws on public posts and comments collected through the [Arctic Shift](https://github.com/ArthurHeitmann/arctic_shift) Reddit archive. The reviewed October baseline has 2,180 r/fatFIRE households, including 1,037 with both net worth and annual spending. The November 27, 2026 snapshot adds 9 r/fatFIRE households and 8 r/ChubbyFIRE households. The page shows the current counts and explains the coverage of each analysis. Survey statistics use 2026 dollars. The retirement timelines retain the originally quoted amounts.

The sample is self-selected and the extraction is imperfect. The page's **Method** section explains the sources, definitions and limitations in detail.

Exhibit 1 uses `data/us_population_benchmark.json` for the fixed comparison with the Federal Reserve’s 2025 Survey of Consumer Finances. The aggregate file records the November 27 U.S. location review and the weighted national ranks in 2026 dollars.

`data/us_spending_benchmark.json` records the November 27 U.S. spending cohort, weighted SCF spending cutoffs, and selected budget lines compared with 2025 BLS Consumer Expenditure Survey averages. The section describes the scope of the SCF spending question and uses 2026 dollars throughout.

`data/spending_source_review.json` stores fixed spending coverage by source and net-worth band, with log-log fits after omitting each type from the November 27 sample. Each account is classified by its retained report, and disclosure rates use households with a net-worth figure.

`data/spending_quantiles.json` stores fixed log-log quantile fits of spending on net worth, household-bootstrap slope intervals, and five-fold comparisons on matched data. The fits omit flagged plans and liquid-only net worth. The results include a sensitivity check allowing the slope to change at $20M and a held-out comparison of net worth, income, and household details.

`data/household_followup.json` records fixed comparisons from the November 27 survey. It includes age-adjusted differences between single and partnered households, a review of itemized per-child expenses, a U.S. state income-tax comparison, and a UK population benchmark. The report describes each cohort and its exclusions.

`data/forum_households.json` contains the December 9 supplemental source review for **Which other forums have useful records?** It pairs firsthand spending with net worth or another stated balance where available, keeps the original currency, and distinguishes recorded years from reported rates and annualized monthly expenses. Amounts can be single figures, reported ranges, or marked bounds. **Earlier survey source** identifies a follow-up on a household already counted in the comparison survey. The supplemental corpus stays separate from the survey fits and filter counts. Archived keyword hits were reviewed against public Reddit pages. Indexed sources were used for targeted searches and are marked where the full page was unavailable. The archive screen dates and the number of source texts screened by subreddit are in the extract.

`data/henry_households.json` contains the December 11 r/HENRYfinance review and the follow-up search outside the main annual-spending thread. The ledger displays nominal USD figures, spending periods and the kind of wealth balance when stated. The fixed comparison in Exhibit 3 uses 2025–26 figures in the survey’s 2026 dollars. It evaluates a spending ceiling at both zero and the reported limit to determine whether the median or quartiles depend on the unknown amount. Each row links to the public source. The extract records archive coverage, the separately disclosed extra principal removed from the comparison, and the reasons some cases appear only in the ledger.

Exhibit 3 also has a net-worth scatter comparing paired HENRYfinance and FatFIRE reports in 2026 dollars. It uses the report filters and the household characteristics available in each source. Markers link to the original accounts, with arrows for limits and whiskers for ranges. Like the ChubbyFIRE comparison, the scatter is unavailable when the moderator-verification filter is selected.

## Rebuilding and publishing

Run from the repository root with Python 3.10 or newer:

```sh
python3 scripts/build_report.py
python3 scripts/build_report.py --check
node scripts/smoke_report.mjs
```

`report.html` is the editable template, including the Google Search Console verification tag. The builder combines the reviewed public extracts in `data/2026-10-31/` with the additions in `data/snapshots/` and the flair assignments in `data/mod_verification.json`, then writes `public/index.html`. The baseline includes a few early-November observations carried forward from the original release. Snapshot filenames specify the last included UTC day. Render an earlier data cutoff with the current template and corrections using `--through YYYY-MM-DD --output /tmp/survey.html`. The build uses the Python standard library and local files. The smoke test uses Node and Chrome, with `CHROME_BIN` available to select the executable.

`public/index.html` is self-contained except for the IBM Plex web fonts. The GitHub Pages workflow checks that the file matches a clean rebuild and that the figures render across all 270 filter combinations, then deploys `public/` on pushes to `main` or a manual run from **Actions**. The Pages source is **GitHub Actions**.

`data/primary_home.json` contains the reviewed market values and total net worth for Exhibit 10. It groups sources by the snapshot in which the household entered the survey.

`data/home_running_costs.json` records selected archived examples that pair home value and annual housing costs. The report lists operating costs and mortgage-inclusive cash outlays with source links. The amounts use the survey's 2026-dollar basis.

`data/housing_tenure.json` contains reviewed primary-residence tenure by source and snapshot for Exhibit 11. The tenure table counts unknowns explicitly and calculates renting shares among documented owners and renters. A renter can own property elsewhere. A follow-up screened the survey source and nearby same-author comments for 100 randomly sampled unknowns and for households with at least $20M in total net worth.

`data/real_estate.json` contains reviewed residential property disclosures for Exhibit 12, likewise grouped by snapshot. The property count is a documented minimum. Separate flags identify personally used second homes and residential rentals. Gross market value and outstanding mortgages are present when the source establishes those amounts. Ownership counts describe documented cases in a targeted review. The paired value comparison takes both values from the same source and shows the medians separately above and below $20M in net worth. The higher band shows how many households disclosed both values and how many of those owned multiple properties.

`data/2026-10-31/investable.json` contains the reviewed balance-sheet figures for Exhibit 13 in 2026 dollars. The builder attaches them to existing survey records by source URL, which lets the exhibit use the same filters. Each matched budget uses explicitly reported spending from the balance-sheet source. A portfolio withdrawal alone leaves spending unknown.

Both housing exhibits share a **Dollars / % of net worth** control for Points, Bands, and Table. Percentage summaries use each household's gross property value divided by its own net worth. The equity figures deduct reported mortgage debt.

`data/cost_of_living.json` joins archived area labels to the anonymous repeat-poster, decomposition and r/ChubbyFIRE records from the October baseline.

## Copyright and reuse

Copyright © 2026 Matthew Lloyd. All rights reserved.

This repository is public so the survey and its methodology can be inspected and discussed. It is not open-source, and no permission is granted to copy, modify, redistribute, or use the page or its original presentation commercially without prior written permission. See [`RIGHTS.md`](RIGHTS.md) for the complete notice.

The underlying forum posts and comments belong to their authors. Household summaries paraphrase and link to those sources.
