"""Build the self-contained report from dated, reviewed snapshots without network access."""

import argparse
import html
import json
import math
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from statistics import median, quantiles
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
BASELINE = date(2026, 10, 31)
FILENAMES = ("data", "panel", "decomp", "chubby")
BASELINE_COUNTS = (2180, 1037, 273, 238, 619)
BASELINE_CHUBBY_TOTAL = 999
CHUBBY_FIELDS = {"nw", "sp", "inc", "rel", "kids", "work"}
COL_BANDS = {"LCOL", "MCOL", "HCOL", "VHCOL"}
FAT_FIELDS = CHUBBY_FIELDS | {
    "liq",
    "plan",
    "age",
    "col",
    "hh",
    "date",
    "sum",
    "url",
    "cat",
    "lux",
    "verified",
}
SOURCE_URL = re.compile(
    r"https://www\.reddit\.com/r/fatFIRE/comments/[a-z0-9]+/(?:comment/[a-z0-9]+/)?"
)
TOKEN = re.compile(r"\{\{([A-Z_]+)\}\}")
FORUMS = {
    "r/ChubbyFIRE": "Archive screen and live review of household budgets, including a first-year retirement ledger.",
    "r/financialindependence": "Indexed longitudinal updates. One later retirement update belongs to a household already in the survey.",
    "r/FatFIREUK": "Indexed balance-sheet updates with recurring expenses in pounds.",
    "r/FIREUK": "Indexed living-cost reports and a first-year retirement account in pounds.",
    "Bogleheads": "The indexed spending discussion gives a tracked annual total. The full thread was unavailable for direct review.",
    "Early Retirement": "The year-end update and opening post give a twelve-month ledger and a balance-sheet change.",
    "r/RichPeoplePF": "Archive screen and live review of spending, mortgages, and assets, including one budget in Canadian dollars.",
    "r/wealth": "Archive screen and live review of annual spending and retirement draw discussions.",
    "r/Rich": "Archive screen and live review of current household budgets. Several candidate posts had been deleted.",
    "Wall Street Oasis": "The clearest complete ledger linked back to r/fatFIRE. Other leads gave a ratio or a balance alone.",
}
BALANCE_BASES = {
    "net_worth": "Net worth",
    "investable": "Investable assets",
    "total_assets": "Total assets",
    "stocks_and_rental_equity": "Stocks and rental equity",
    "financial_assets": "Financial assets",
}
SPENDING_BASES = {"recorded_year": "Recorded year", "annual_rate": "Reported annual rate", "monthly_rate": "Annualized monthly"}
CURRENCIES = {"USD": "$", "GBP": "£", "CAD": "C$"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def paired(row):
    return row["nw"] is not None and row["sp"] is not None


def script_json(value):
    return json.dumps(
        value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).replace("<", "\\u003c")


def readable(day):
    return f"{day:%B} {day.day}, {day.year}"


def forum_amount(amount, currency, bound=None):
    values = amount if isinstance(amount, list) else [amount]
    if (
        len(values) not in (1, 2)
        or any(type(value) not in (int, float) or not math.isfinite(value) or value <= 0 for value in values)
        or values != sorted(values)
        or bound not in (None, "above", "below")
        or (bound and len(values) != 1)
    ):
        raise ValueError(f"Invalid financial amount in the supplemental survey: {amount!r}")
    sign = {"above": "≥", "below": "≤"}.get(bound, "")
    return sign + "–".join(f"{CURRENCIES[currency]}{value:,.0f}" for value in values)


def forum_source_matches(url, forum):
    source = urlsplit(url)
    if source.scheme != "https" or source.username or source.password:
        return False
    if forum.startswith("r/"):
        return (
            source.netloc == "www.reddit.com"
            and re.fullmatch(rf"/{re.escape(forum)}/comments/[a-z0-9]+/(?:comment/[a-z0-9]+/)?", source.path, re.I)
            and not source.query
        )
    return source.netloc == {
        "Bogleheads": "www.bogleheads.org",
        "Early Retirement": "www.early-retirement.org",
        "Wall Street Oasis": "www.wallstreetoasis.com",
    }[forum]


def henry_household_tables(records, end):
    review = read_json(ROOT / "data" / "henry_households.json")
    reviewed_on = date.fromisoformat(review["reviewed_on"])
    scope = "Fixed comparison of source-reviewed r/HENRYfinance households and the working r/fatFIRE survey records."
    row_scope = "Source figures are in nominal dollars and do not follow the filters."
    spending_labels = {**SPENDING_BASES, "trailing_year": "Tracked 12 months"}
    balance_labels = {**BALANCE_BASES, "retirement_accounts": "Retirement accounts"}
    source_urls = set()
    eligible = []
    plot_points = []
    details = []

    for row in review["records"]:
        source = row["source"]
        month = date.fromisoformat(row["month"] + "-01")
        spending_year = row.get("spending_year")
        related = row.get("related_source")
        if (
            not forum_source_matches(source, "r/HENRYfinance")
            or source in source_urls
            or month > reviewed_on
            or ("balance" in row) != ("balance_basis" in row)
            or (spending_year is not None) != (row["spending_basis"] == "recorded_year")
            or (spending_year is not None and (type(spending_year) is not int or spending_year > month.year))
            or (related and not forum_source_matches(related, "r/ChubbyFIRE"))
        ):
            raise ValueError(f"Invalid or duplicate HENRYfinance household source: {source}")
        source_urls.add(source)

        spending = row["annual_spending"]
        spending_bound = row.get("spending_bound")
        income = row.get("income")
        income_label = forum_amount(income, "USD") if income is not None else "–"
        spend_label = forum_amount(spending, "USD", spending_bound)
        balance_label = "–"
        if "balance" in row:
            amount = forum_amount(row["balance"], "USD", row.get("balance_bound"))
            basis = balance_labels[row["balance_basis"]]
            balance_label = f"{html.escape(amount)}<small>{html.escape(basis)}</small>"
        basis = f"{spending_year} ledger" if spending_year else spending_labels[row["spending_basis"]]
        reason = row.get("comparison_exclusion")
        year = spending_year or month.year
        cpi = review["cpi_factors"].get(str(year))
        if cpi is not None and not reason:
            spend_values = spending if isinstance(spending, list) else [spending]
            principal = row.get("excluded_principal", 0)
            if not 0 <= principal < min(spend_values):
                raise ValueError(f"Invalid principal adjustment for HENRYfinance source: {source}")
            real_spending = [(value - principal) * cpi for value in spend_values]
            if income is not None and 2025 <= year <= 2026 and spending_bound != "above":
                income_midpoint = median(income) if isinstance(income, list) else income
                eligible.append((income_midpoint * cpi, median(real_spending), spending_bound, source))
            if row.get("balance_basis") == "net_worth":
                balance = row["balance"]
                balances = balance if isinstance(balance, list) else [balance]
                point = {"url": source, "year": year, **row.get("household", {})}
                for key, values, bound in (
                    ("nw", [value * cpi / 1_000_000 for value in balances], row.get("balance_bound")),
                    ("sp", [value / 1_000 for value in real_spending], spending_bound),
                ):
                    point[key] = median(values)
                    if len(values) > 1:
                        point[f"{key}Range"] = values
                    if bound:
                        point[f"{key}Bound"] = bound
                if principal:
                    point["spendingAdjusted"] = True
                plot_points.append(point)
        reason_text = f" {html.escape(reason)}" if reason else ""
        links = f'<a href="{html.escape(source)}">Source</a>'
        if related:
            links += f' · <a href="{html.escape(related)}">Earlier report</a>'
        details.append(
            f'<tr><th scope="row">{month:%b %Y}</th>'
            f'<td class="num">{html.escape(income_label)}</td>'
            f'<td class="num strong">{html.escape(spend_label)}<small>{html.escape(basis)}</small></td>'
            f'<td class="num">{balance_label}</td>'
            f'<td>{html.escape(row["note"])}{reason_text} {links}.</td></tr>'
        )

    fatfire = [
        row for row in records
        if "2025-01" <= (row.get("date") or "") <= end.isoformat()[:7]
        and row["work"] == "working" and (row["inc"] or 0) > 0 and paired(row)
        and row["sp"] > 0 and row["nw"] > 0 and not row["liq"] and not row["plan"]
    ]
    comparisons = []
    counts = []
    main_thread = "/comments/1p1eata/"

    def spending_cell(values, ceilings=()):
        count = len(values) + len(ceilings)
        if count < 5:
            return f'<td class="num">–<small>n={count} · fewer than 5</small></td>'
        # Quartiles are monotone in each observation. These endpoints bracket
        # the statistics without assigning a point estimate to a bounded case.
        lower = quantiles(values + [0] * len(ceilings), n=4, method="inclusive")
        upper = quantiles([*values, *ceilings], n=4, method="inclusive") if ceilings else lower
        q1, middle, _ = lower
        _, upper_middle, q3 = upper
        median_label = f"${middle / 1000:,.0f}K"
        if middle != upper_middle:
            median_label += f"–${upper_middle / 1000:,.0f}K"
        interval = " · possible middle-half range" if lower[::2] != upper[::2] else ""
        return (f'<td class="num strong">{median_label}'
                f'<small>${q1 / 1000:,.0f}K–${q3 / 1000:,.0f}K · n={count}{interval}</small></td>')

    for label, low, high in (("$250K–<$500K", 250, 500), ("$500K–<$1M", 500, 1000), ("$1M–<$2M", 1000, 2000)):
        henry_group = [row for row in eligible if low * 1_000 <= row[0] < high * 1_000]
        ff_group = [row for row in fatfire if low <= row["inc"] < high]
        counts.extend(henry_group)
        wealth = f'${median(row["nw"] for row in ff_group):.1f}M' if len(ff_group) >= 5 else "–"
        comparisons.append(
            f'<tr><th scope="row">{html.escape(label)}</th>'
            + spending_cell([spend for _, spend, bound, _ in henry_group if bound is None],
                            [spend for _, spend, bound, _ in henry_group if bound == "below"])
            + spending_cell([row["sp"] * 1_000 for row in ff_group])
            + f'<td class="num">{wealth}</td></tr>'
        )
    main_count = sum(main_thread in source for _, _, _, source in counts)
    balance_count = sum("balance" in row for row in review["records"])
    followup = review["followup_archive"]
    dataset = "https://github.com/matthewlloyd/fatfire-spending-survey/blob/main/data/henry_households.json"
    return f"""
      <p class="small" data-stat-fixed="{scope}">Median spending is shown above the middle half and sample size in each cell. The r/HENRYfinance rows give a small comparison of households with similar incomes. Few gave a wealth figure, so the table describes spending by income and cannot measure the effect of wealth.</p>
      <div class="table-wrap"><table id="henry-income-table" aria-label="Spending by income in r/HENRYfinance and r/fatFIRE">
        <thead><tr><th scope="col">Annual pre-tax income</th><th scope="col" class="num">r/HENRYfinance<small>Annual spending</small></th>
          <th scope="col" class="num">r/fatFIRE<small>Annual spending</small></th><th scope="col" class="num">r/fatFIRE<small>Median net worth</small></th></tr></thead>
        <tbody>{''.join(comparisons)}</tbody>
      </table></div>
      <p class="small muted" data-stat-fixed="{scope}">The {readable(reviewed_on)} review includes {len(details)} HENRYfinance households. {balance_count} give a net worth or other balance. {len(counts)} qualify for the comparison, including {main_count} from <a href="https://www.reddit.com/r/HENRYfinance/comments/1p1eata/">one annual-spending discussion</a>. The follow-up screened {followup['comments']:,} comments across {followup['threads']} other threads and {followup['posts']} further archived posts, alongside indexed Reddit searches. The samples are self-selected and can differ in age, children and location.</p>
      <p class="small muted" data-stat-fixed="{scope}">Both columns use 2026 U.S. dollars and 2025–26 figures. I annualized monthly rates and used midpoints of reported ranges. Where a household gave only a spending ceiling, I computed quartiles with spending at zero and at the ceiling. I removed separately disclosed extra car-loan principal and skipped totals that bundled large one-offs or income tax with ordinary spending. r/fatFIRE uses working households reporting all three figures through {readable(end)}, excluding projected budgets and liquid-only balances.</p>
      <details class="exhibit-notes"><summary>Reviewed household records</summary>
        <p class="small muted"><span data-stat-fixed="{row_scope}">Amounts are in U.S. dollars for the period stated. The notes identify ledger subtotals, estimated balances and older records. A dash means the source did not give a figure.</span> <a href="{dataset}">Source data</a>.</p>
        <div class="table-wrap"><table id="henry-household-table" aria-label="Source-reviewed HENRYfinance household records">
          <thead><tr><th scope="col">Report date</th><th scope="col" class="num">Pre-tax income</th><th scope="col" class="num">Annual spending</th><th scope="col" class="num">Balance</th><th scope="col">Context and source</th></tr></thead>
          <tbody>{''.join(details)}</tbody>
        </table></div>
      </details>""", plot_points


def forum_household_tables():
    review = read_json(ROOT / "data" / "forum_households.json")
    reviewed_on = date.fromisoformat(review["reviewed_on"])
    first = date.fromisoformat(review["archive_from"])
    last = date.fromisoformat(review["archive_through"])
    new, updates = Counter(), Counter()
    sources, earlier = set(), set()
    details = []
    for row in review["records"]:
        forum, url, currency = row["forum"], row["source"], row["currency"]
        month = date.fromisoformat(row["month"] + "-01")
        prior = row.get("prior_survey_source")
        related = row.get("related_source")
        if (
            forum not in FORUMS
            or not forum_source_matches(url, forum)
            or url in sources
            or not first <= month <= reviewed_on
            or currency not in CURRENCIES
            or row["spending_basis"] not in SPENDING_BASES
            or ("balance" in row) != ("balance_basis" in row)
            or row.get("balance_basis") not in BALANCE_BASES.keys() | {None}
            or row.get("spending_scope") not in (None, "core")
            or ("spending_year" in row) != (row["spending_basis"] == "recorded_year")
            or (prior and prior in earlier)
            or any(
                link and not any(forum_source_matches(link, label) for label in FORUMS)
                for link in (prior, related)
            )
        ):
            raise ValueError(f"Invalid or duplicate supplemental household source: {url}")
        sources.add(url)
        if prior:
            earlier.add(prior)
            updates[forum] += 1
        else:
            new[forum] += 1

        spend = forum_amount(row["annual_spending"], currency, row.get("spending_bound"))
        basis = SPENDING_BASES[row["spending_basis"]]
        if row.get("spending_year"):
            basis = f'{row["spending_year"]} actual'
        if row.get("spending_scope") == "core":
            basis += " · core expenses"
        balance = "–"
        if "balance" in row:
            amount = forum_amount(row["balance"], currency, row.get("balance_bound"))
            label = BALANCE_BASES[row["balance_basis"]]
            if row.get("balance_month"):
                label += " · " + date.fromisoformat(row["balance_month"] + "-01").strftime("%b %Y")
            balance = f"{html.escape(amount)}<small>{html.escape(label)}</small>"
        if "investable" in row:
            investable = forum_amount(row["investable"], currency)
            balance += f"<small>{html.escape(investable)} investable</small>"
        source_label = "Indexed source" if row.get("indexed_source") else "Source"
        links = [f'<a href="{html.escape(url)}">{source_label}</a>']
        if prior:
            links.append(f'<a href="{html.escape(prior)}">Earlier survey source</a>')
        if related:
            links.append(f'<a href="{html.escape(related)}">Related report</a>')
        links = " · ".join(links)
        details.append(
            f'<tr><th scope="row">{html.escape(forum)}<small>{month:%b %Y}</small></th>'
            f'<td class="num strong">{html.escape(spend)}<small>{html.escape(basis)}</small></td>'
            f'<td class="num">{balance}</td><td>{html.escape(row["note"])} {links}.</td></tr>'
        )

    new_count = sum(new.values())
    update_count = sum(updates.values())
    balances = sum("balance" in row for row in review["records"])
    screened = sum(review["archive_screened"].values())
    counts = []
    for forum, note in FORUMS.items():
        source = (
            ' <a href="https://www.wallstreetoasis.com/forum/investment-banking/fatfire-at-37-years-old">Cross-post</a>.'
            if forum == "Wall Street Oasis" else ""
        )
        counts.append(
            f'<tr><th scope="row">{html.escape(forum)}</th><td class="num">{new[forum]}</td>'
            f'<td class="num">{updates[forum]}</td><td>{html.escape(note)}{source}</td></tr>'
        )
    followups = "follow-up" if update_count == 1 else "follow-ups"
    dataset = "https://github.com/matthewlloyd/fatfire-spending-survey/blob/main/data/forum_households.json"
    return f"""
      <p class="small"><span data-stat-fixed="The supplemental source review is independent of the report filters.">
        The {readable(reviewed_on)} review added <strong>{new_count} household records</strong> and
        {update_count} {followups} from previously counted households. {balances} records include a wealth or asset balance.</span>
        <a href="{dataset}">Supplemental dataset</a>.</p>
      <div class="table-wrap"><table aria-label="Coverage of the additional forum review">
        <thead><tr><th scope="col">Community</th><th scope="col" class="num">New records</th>
          <th scope="col" class="num">Follow-ups</th><th scope="col">What the review found</th></tr></thead>
        <tbody>{"".join(counts)}</tbody>
      </table></div>
      <p class="small muted"><span data-stat-fixed="Archive count refers to readable text from the corpus used for the keyword screen.">
        The archive screen examined {screened:,} posts and comments from {readable(first)} through {readable(last)}.</span>
        Searches of indexed pages added leads through the review date. We dropped removed or deleted Reddit sources, third-party examples,
        and plans without actual spending. Matching Reddit accounts and explicit cross-posts count once. Different handles across sites can still overlap.
        The added records form a separate comparison sample. Dollar and pound amounts are as reported, with monthly rates multiplied by twelve.</p>
      <details>
        <summary>View the source-linked spending records</summary>
        <div class="table-wrap"><table aria-label="Supplemental household spending and balances by forum">
          <thead><tr><th scope="col">Forum and source date</th><th scope="col" class="num">Annual spending</th>
            <th scope="col" class="num">Balance</th><th scope="col">Context and source</th></tr></thead>
          <tbody>{"".join(details)}</tbody>
        </table></div>
      </details>"""


def source_id(row):
    return row["url"].rstrip("/").rsplit("/", 1)[-1]


def attach_income_followup(records, reviewed, through):
    households = {row["url"]: row for row in records}
    for disclosure in reviewed:
        if date.fromisoformat(disclosure["available_on"]) > through:
            continue
        household = households.get(disclosure["household"])
        source, income = disclosure["source"], disclosure["income"]
        if (
            household is None
            or not paired(household)
            or household["inc"] is not None
            or not SOURCE_URL.fullmatch(source)
            or type(income) not in (int, float)
            or not math.isfinite(income)
            or income <= 0
        ):
            raise ValueError(f"Invalid income follow-up: {disclosure['household']}.")
        household["inc"] = income
        if source != household["url"]:
            household["incomeSource"] = source


def attach_investable_assets(records, reviewed):
    sources = {row["url"]: row for row in records}
    if not reviewed.keys() <= sources.keys():
        raise ValueError("Investable assets refer to missing r/fatFIRE sources.")
    for url, amounts in reviewed.items():
        if (
            not {"total", "investable"} <= amounts.keys()
            or not amounts.keys() <= {"total", "investable", "spend", "home", "private"}
            or any(
                type(amount) not in (int, float)
                or not math.isfinite(amount)
                or amount <= 0
                for amount in amounts.values()
            )
            or amounts["investable"] > amounts["total"]
            or sum(amounts.get(field, 0) for field in ("home", "private"))
            > amounts["total"] - amounts["investable"] + 0.002
        ):
            raise ValueError(f"Invalid investable asset amounts for {url}.")
        sources[url]["assets"] = amounts


def attach_primary_homes(records, reviewed):
    sources = {row["url"]: row for row in records}
    if not reviewed.keys() <= sources.keys():
        raise ValueError("Primary-home values refer to missing r/fatFIRE sources.")
    for url, amounts in reviewed.items():
        if amounts.keys() != {"total", "value"} or any(
            type(amount) not in (int, float) or not math.isfinite(amount) or amount <= 0
            for amount in amounts.values()
        ):
            raise ValueError(f"Invalid primary-home amounts for {url}.")
        sources[url]["primaryHome"] = amounts


def attach_real_estate(records, reviewed):
    sources = {row["url"]: row for row in records}
    if not reviewed.keys() <= sources.keys():
        raise ValueError("Residential property disclosures refer to missing sources.")
    for url, disclosure in reviewed.items():
        required = {"total", "properties"}
        flags = {"secondHome", "rentals"}
        amounts = {"value", "mortgage"}
        if (
            not required <= disclosure.keys() <= required | flags | amounts
            or type(disclosure["properties"]) is not int
            or disclosure["properties"] < 0
            or any(disclosure.get(field, True) is not True for field in flags)
            or ("secondHome" in disclosure and disclosure["properties"] < 2)
            or (disclosure["properties"] == 0 and disclosure.keys() != required)
            or any(
                type(disclosure[field]) not in (int, float)
                or not math.isfinite(disclosure[field])
                or disclosure[field] < 0
                or (field != "mortgage" and disclosure[field] == 0)
                for field in {"total", "value", "mortgage"} & disclosure.keys()
            )
        ):
            raise ValueError(f"Invalid residential property disclosure for {url}.")
        sources[url]["realEstate"] = disclosure


def attach_housing_tenure(records, reviewed):
    sources = {row["url"]: row for row in records}
    if not reviewed.keys() <= sources.keys():
        raise ValueError("Housing tenure refers to missing r/fatFIRE sources.")
    for url, tenure in reviewed.items():
        if tenure not in {"own", "rent", "other"}:
            raise ValueError(f"Invalid housing tenure for {url}.")
        sources[url]["tenure"] = tenure


def attach_cost_of_living(rows, reviewed):
    for index, band in reviewed.items():
        i = int(index)
        if str(i) != index or not 0 <= i < len(rows) or band not in COL_BANDS:
            raise ValueError(f"Invalid cost-of-living label at row {index}.")
        rows[i]["col"] = band


def us_population_benchmark(through):
    benchmark = read_json(ROOT / "data" / "us_population_benchmark.json")
    cutoff = date.fromisoformat(benchmark["through"])
    if cutoff > through:
        return ""

    def dollars(amount):
        return f"${amount / 1e6:.3g}M" if amount >= 1_000_000 else f"${amount / 1e3:,.0f}K"

    def cells(measure):
        return "".join(
            f'<td class="num{(" strong" if index == 1 else "")}">{dollars(quartile["amount"])}'
            f'<small>Top {100 - quartile["percentile"]:.1f}%</small></td>'
            for index, quartile in enumerate(measure["quartiles"])
        )

    wealth = benchmark["net_worth"]
    income = benchmark["income"]
    paired = benchmark["both"]
    year = benchmark["benchmark_year"]
    median_wealth_rank = 100 - wealth["quartiles"][1]["percentile"]
    median_income_rank = 100 - income["quartiles"][1]["percentile"]
    top_wealth = 100 * wealth["top_one"] / wealth["households"]
    top_income = 100 * income["top_one"] / income["households"]

    return f"""    <div class="exhibit" id="us-population-benchmark" aria-labelledby="us-population-title" tabindex="-1">
      <div class="exhibit-cap">
        <h3 id="us-population-title">How FatFIRE households rank in the U.S.</h3>
      </div>
      <p class="small">Among {benchmark["cohort"]:,} survey households with U.S. location evidence, the median reported net worth ranked in about the <strong>top {median_wealth_rank:.0f}%</strong> nationally and median household income ranked in about the <strong>top {median_income_rank:.0f}%</strong>. The table shows the national rank of each survey quartile.</p>
      <div class="table-wrap">
        <table id="us-population-table" aria-label="Survey quartiles and their U.S. population ranks">
          <thead>
            <tr><th scope="col">Measure</th><th scope="col" class="num">Lower quartile</th><th scope="col" class="num">Median</th><th scope="col" class="num">Upper quartile</th></tr>
          </thead>
          <tbody>
            <tr><th scope="row">Total net worth<small>{wealth["households"]:,} households</small></th>{cells(wealth)}</tr>
            <tr><th scope="row">Annual income before tax<small>{income["households"]:,} households</small></th>{cells(income)}</tr>
          </tbody>
        </table>
      </div>
      <p class="small" data-stat-fixed="Fixed U.S. location review through {readable(cutoff)}. The national ranks use the {year} Survey of Consumer Finances.">The estimated U.S. top 1% cutoffs were <strong>{dollars(wealth["top_one_cutoff"])} in net worth</strong> and <strong>{dollars(income["top_one_cutoff"])} in annual income</strong>. About {top_wealth:.0f}% of the survey’s U.S. wealth reporters and {top_income:.0f}% of its income reporters reached those respective cutoffs. Of {paired["households"]:,} households with both figures, {paired["top_five"]:,} ranked in the top 5% on both and {paired["top_one"]:,} ranked in the top 1% on both.</p>
      <p class="small muted">Ranks use the weighted {year} Survey of Consumer Finances across U.S. families of all ages and regions. SCF income covers calendar {year - 1}. Both sets of figures use 2026 dollars. Survey wealth uses total net worth, and each row uses households that reported that measure. <a href="https://www.federalreserve.gov/econres/scfindex.htm">Federal Reserve survey data</a> · <a href="https://www.bls.gov/cpi/tables/supplemental-files/">BLS inflation data</a>.</p>
    </div>"""


def us_spending_benchmark(through):
    benchmark = read_json(ROOT / "data" / "us_spending_benchmark.json")
    if date.fromisoformat(benchmark["through"]) > through:
        return ""

    def dollars(value):
        thousands = value / 1_000
        return f"${thousands:.1f}K" if thousands < 10 else f"${thousands:,.0f}K"

    def cells(values):
        return "".join(f'<td class="num">{dollars(value)}</td>' for value in values)

    scf, ce, survey = (benchmark[key] for key in ("scf", "ce", "survey"))
    scf_rows = "\n".join(
        f'<tr><th scope="row">{percentile}th</th>{cells(cutoffs)}</tr>'
        for percentile, cutoffs in zip(scf["percentiles"], zip(*scf["cutoffs"]))
    )
    ce_rows = "\n".join(
        f'<tr><th scope="row">{html.escape(label)}</th>{cells(amounts)}</tr>'
        for label, *amounts in ce["lines"]
    )
    q1, middle, q3 = map(dollars, survey["quartiles"])
    earlier = dollars(benchmark["examples"]["2023"])
    later = dollars(benchmark["examples"]["2025_ex_mortgage"])
    return f"""    <div class="exhibit" id="us-spending-benchmark" aria-labelledby="us-spending-title" tabindex="-1">
      <div class="exhibit-cap"><h3 id="us-spending-title">How unusual is this spending in the U.S.?</h3></div>
      <p class="small" data-stat-fixed="Fixed November 27 U.S. location review.">Among {survey['households']} survey households with U.S. location evidence and a spending figure after excluding flagged plans, median reported spending was <strong>{middle} a year</strong>. The middle half reported {q1}–{q3}. The underlying budgets vary in their treatment of taxes, housing payments, and one-time costs.</p>
      <div class="table-wrap">
        <table id="us-spending-percentiles" aria-label="U.S. annual spending percentiles excluding rent, mortgage, and retirement contributions">
          <thead><tr><th scope="col">Percentile</th><th scope="col" class="num">All U.S. families</th><th scope="col" class="num">Couples with children</th></tr></thead>
          <tbody>{scf_rows}</tbody>
        </table>
      </div>
      <p class="small muted"><span data-stat-fixed="Fixed federal benchmark. The table uses survey weights and pools the five spending imputations.">The {scf['year']} Survey of Consumer Finances asks families about annual spending including one-off purchases and excluding rent, mortgage payments, and retirement contributions. The table uses {scf['families'][0]:,} interviewed families, with {scf['families'][1]:,} classified as couples with children. Apply the cutoffs to spending measured on that basis.</span> <a href="https://www.federalreserve.gov/econres/scfindex.htm">Federal Reserve data</a> · <a href="https://www.federalreserve.gov/econres/notes/feds-notes/measuring-spending-in-the-survey-of-consumer-finances-20261009.html">Spending definition</a>.</p>
      <p class="small"><span data-stat-fixed="Two selected four-person New Jersey households. Figures are in 2026 dollars after removing the stated mortgage line where applicable.">One family tracked about <strong>{earlier} in 2026 dollars</strong> in a year with no mortgage. It falls between the 95th and 99th percentiles for couples with children on the federal scale. A second family's budget was about <strong>{later} after removing its mortgage</strong>, above the 99th-percentile cutoff. These are approximate comparisons for two itemized budgets.</span> <a href="https://www.reddit.com/r/fatFIRE/comments/18vf3m3/">2023 ledger</a> · <a href="https://www.reddit.com/r/fatFIRE/comments/1n1s3au/comment/nb4po4a/">2025 budget</a>.</p>
      <div class="table-wrap">
        <table id="us-spending-bills" aria-label="Selected household bills compared with national Consumer Expenditure Survey averages">
          <thead><tr><th scope="col">Annual bill</th><th scope="col" class="num">U.S. mean</th><th scope="col" class="num">2023</th><th scope="col" class="num">2025</th></tr></thead>
          <tbody>{ce_rows}</tbody>
        </table>
      </div>
      <p class="small muted"><span data-stat-fixed="Fixed comparison of two household reports and national BLS category means.">In the same two budgets, food and property taxes were much higher than the national means, while vehicle insurance was close. The national food and vehicle insurance averages are for married couples with children, who averaged four people. The property-tax average uses homeowners of all family sizes. All amounts use 2026 prices.</span> <a href="https://fred.stlouisfed.org/release/tables?eid=1199724&amp;rid=479">BLS family expenditures</a> · <a href="https://fred.stlouisfed.org/series/CXU220211LB1702M">BLS homeowner property taxes</a>.</p>
    </div>"""


def household_followup(through):
    review = read_json(ROOT / "data" / "household_followup.json")
    keys = ("RELATIONSHIP_AGE", "CHILD_COSTS", "STATE_TAX", "UK_POPULATION")
    cutoff = date.fromisoformat(review["through"])
    if cutoff > through:
        return dict.fromkeys(keys, "")

    def thousands(value):
        return f"${value:,.0f}K"

    def millions(value):
        return f"${value:.1f}M"

    def lower_percent(estimate):
        return f"{-estimate['gap']:.0f}% lower"

    def gap_cell(result):
        low, high = result["interval"]
        return f'<td class="num">{lower_percent(result)}<small>95% interval {abs(high):.0f}%–{abs(low):.0f}% lower</small></td>'

    relationship = review["relationship"]
    population = "\n".join(
        f'<tr><th scope="row">{age["label"]}</th><td class="num">{age["median"]:.0f}<small>{age["count"]:,} reported age</small></td>'
        f'<td class="num">{millions(nw["median"])}<small>{nw["count"]:,} reported wealth</small></td>'
        f'<td class="num">{thousands(sp["median"])}<small>{sp["count"]:,} reported spending</small></td></tr>'
        for age, nw, sp in zip(relationship["age"], relationship["nw"], relationship["sp"])
    )
    ages = "\n".join(
        f'<tr><th scope="row">{band}</th><td class="num">{single:,}</td><td class="num">{couple:,}</td></tr>'
        for band, single, couple in relationship["age_bands"]
    )
    gaps = "\n".join(
        f'<tr><th scope="row">{measure}</th><td class="num">{fit["count"]:,}<small>{fit["singles"]} single</small></td>'
        f'{gap_cell(fit["raw"])}{gap_cell(fit["age"])}</tr>'
        for measure, fit in (("Total net worth", relationship["nw_fit"]), ("Annual spending", relationship["sp_fit"]))
    )
    spend_fit = relationship["sp_fit"]
    relationship_html = f"""    <div class="exhibit" id="household-by-age" aria-labelledby="household-by-age-title">
      <div class="exhibit-cap"><h3 id="household-by-age-title">Are single households just younger?</h3></div>
      <p class="small" data-stat-fixed="Fixed November 27 survey snapshot comparing both household types. Counts use the records available for each measure.">The typical single respondent was <strong>33</strong> and the typical married or partnered respondent was <strong>39</strong>. Comparing households at similar ages explains about half the net-worth gap in the age-matched sample. It explains a smaller part of the spending gap.</p>
      <div class="table-wrap"><table class="review-table" aria-label="Single and partnered households before adjusting for age">
        <thead><tr><th scope="col">Household type</th><th scope="col" class="num">Median age</th><th scope="col" class="num">Median net worth</th><th scope="col" class="num">Median spending</th></tr></thead>
        <tbody>{population}</tbody>
      </table></div>
      <details class="exhibit-contents"><summary>See household counts by age</summary>
        <div class="table-wrap"><table aria-label="Household type by age">
          <thead><tr><th scope="col">Age</th><th scope="col" class="num">Single</th><th scope="col" class="num">Married or partnered</th></tr></thead>
          <tbody>{ages}</tbody>
        </table></div>
      </details>
      <div class="table-wrap"><table class="review-table" aria-label="Single-household gap versus couples on the same sample before and after age adjustment">
        <thead><tr><th scope="col">Outcome</th><th scope="col" class="num">Households</th><th scope="col" class="num">Before adjustment</th><th scope="col" class="num">After age adjustment</th></tr></thead>
        <tbody>{gaps}</tbody>
      </table></div>
      <p class="small muted" data-stat-fixed="Fixed complete age cohorts. The intervals come from 1,000 household resamples.">The adjusted fits compare five-year age bands with at least five households of each type. That covers ages 25–49 for net worth and 25–39 for spending. The table compares geometric means on the same records before and after adjustment, excluding liquid-only wealth or planned spending for the relevant fit. Among {spend_fit['wealth_count']} spending records that also give total wealth, the gap moves from {lower_percent(spend_fit['wealth_before'])} to {lower_percent(spend_fit['wealth_after'])} after accounting for age and net worth together. The comparison describes household totals and includes households with children.</p>
    </div>"""

    child = review["children"]
    child_rows = "\n".join(
        f'<tr><th scope="row">{label}</th><td class="num">{figures["n"]}</td>'
        f'<td class="num">{thousands(figures["median"])}</td><td class="num">{thousands(figures["low"])}–{thousands(figures["high"])}</td></tr>'
        for label, figures in [*child["rows"], ("All reviewed budgets", child["overall"])]
    )
    child_html = f"""    <div class="exhibit" id="spending-per-child" aria-labelledby="spending-per-child-title">
      <div class="exhibit-cap"><h3 id="spending-per-child-title">What do households report spending per child?</h3></div>
      <p class="small" data-stat-fixed="Fixed review of the November 27 survey. Child counts and expense lines come from the household’s report.">Of {child['tagged']:,} households marked as having children, {child['count_leads']} had a possible count or family-size clue. The survey records whether a household has children. It has no complete child count. We reviewed {child['priced']} budgets with a separate child-expense figure and retained {child['overall']['n']} with a supported child count and a usable billed expense. The median was <strong>{thousands(child['overall']['median'])} per child per year</strong> in this group.</p>
      <div class="table-wrap"><table aria-label="Reported annual direct expenses per child">
        <thead><tr><th scope="col">Household size</th><th scope="col" class="num">Budgets</th><th scope="col" class="num">Median per child</th><th scope="col" class="num">Middle half</th></tr></thead>
        <tbody>{child_rows}</tbody>
      </table></div>
      <p class="small muted">We divide each household’s reported care, tuition or activity line by its child count and give each household one observation. The amounts are in 2026 dollars. Separate nanny bills, housing and other expenses may be outside the line. The estimates describe households that itemized these costs. One household paid about $49K a year for daycare for two children. Another paid $200K for three children’s tuition and activities. <a href="https://www.reddit.com/r/fatFIRE/comments/1tyw6kn/">Daycare</a> · <a href="https://www.reddit.com/r/fatFIRE/comments/1xi0tjh/comment/19ruk7qxoucyt/">Tuition and activities</a>.</p>
    </div>"""

    states = review["state_tax"]
    state_rows = "\n".join(
        f'<tr><th scope="row">{row["label"]}</th><td class="num">{row["classified"]}</td>'
        f'<td class="num">{row["count"]}</td><td class="num">{millions(row["nw"])}</td>'
        f'<td class="num">{thousands(row["sp"])}</td><td class="num">{row["col_known"]}</td></tr>'
        for row in states["rows"]
    )
    state_html = f"""    <div class="exhibit" id="spending-by-state-tax" aria-labelledby="spending-by-state-tax-title">
      <div class="exhibit-cap"><h3 id="spending-by-state-tax-title">Spending in states with different income taxes</h3></div>
      <p class="small" data-stat-fixed="Fixed November 27 U.S. location review, grouped by 2026 state tax schedules.">We could place {states['located']} of {states['us']} U.S. households in one state or the District of Columbia. The table compares places with no tax on wages and places with a top ordinary income-tax rate of at least 9%. The median spending was higher in the no-wage-tax group, but that comparison uses just seven complete budgets there and 45 in the high-rate group.</p>
      <div class="table-wrap"><table aria-label="Reported wealth and spending by state income tax group">
        <thead><tr><th scope="col">2026 state tax group</th><th scope="col" class="num">Located</th><th scope="col" class="num">Wealth and spending</th><th scope="col" class="num">Median net worth</th><th scope="col" class="num">Median spending</th><th scope="col" class="num">Cost of living known</th></tr></thead>
        <tbody>{state_rows}</tbody>
      </table></div>
      <p class="small muted">We exclude projected spending and liquid-only wealth. The larger spending sample is mainly California and New York. Only three no-wage-tax cases had a cost-of-living band, and no pairs matched on that band, household type, children, and work status. The spending figures also vary in whether they include taxes. The top state rate describes the tax schedule, while each household’s actual bill depends on its income, filing status and other taxes. Washington is in the no-wage-tax group and has a separate capital-gains tax. <a href="https://taxfoundation.org/data/all/state/state-income-tax-rates-2026/">State rate schedules</a>.</p>
    </div>"""

    uk = review["uk"]
    wealth, income = uk["wealth"], uk["income"]

    def pounds(value):
        return f"£{value / 1_000_000:.1f}M" if value >= 1_000_000 else f"£{value / 1_000:,.0f}K"

    uk_html = f"""    <div class="exhibit" id="uk-population-benchmark" aria-labelledby="uk-population-title">
      <div class="exhibit-cap"><h3 id="uk-population-title">How FatFIRE households rank in the UK</h3></div>
      <p class="small" data-stat-fixed="Fixed review of publicly readable statements from the November 27 snapshot. Wealth is benchmarked in Great Britain and income across the UK.">In a small review of UK-based respondents, the median of four usable net-worth figures cleared the published Great Britain top 1% threshold. Both usable before-tax income figures fell within the highest published UK household-income band.</p>
      <div class="table-wrap"><table class="review-table" aria-label="UK-based FatFIRE respondents and national percentile thresholds">
        <thead><tr><th scope="col">Measure</th><th scope="col" class="num">Survey households</th><th scope="col" class="num">Survey median</th><th scope="col" class="num">National reference point</th></tr></thead>
        <tbody>
          <tr><th scope="row">Total household wealth <small>Great Britain</small></th><td class="num">{wealth['count']}</td><td class="num">{pounds(wealth['median'])}</td><td class="num">{pounds(wealth['cutoff99'])}<small>99th percentile</small></td></tr>
          <tr><th scope="row">Gross household income <small>United Kingdom</small></th><td class="num">{income['count']}</td><td class="num">{pounds(income['median'])}</td><td class="num">{pounds(income['cutoff_top'])}<small>About the {100 - income['share_top']}th percentile</small></td></tr>
        </tbody>
      </table></div>
      <p class="small muted">The ONS wealth distribution covers 2020–22 and includes private pension wealth. Three of the four survey balances exceeded its 99th percentile. The lowest was between the {wealth['lower_rank']}th and {wealth['lower_rank']+1}th percentiles. The 2024–25 Family Resources Survey income tables put {income['share_top']}% of households in their open-ended top band, which gives a lower bound on rank. We used reported UK residence and current comparable amounts, included primary-home equity where given, converted explicitly US-denominated wealth at the posting-month exchange rate and restated amounts in January–October 2026 pounds using UK CPI. <a href="https://www.ons.gov.uk/peoplepopulationandcommunity/personalandhouseholdfinances/incomeandwealth/adhocs/3134distributionofaggregatehouseholdwealthandwealthcomponentsbypercentileswealthingreatbritainapril2020tomarch2022">ONS wealth percentiles</a> · <a href="https://www.gov.uk/government/statistics/family-resources-survey-financial-year-2024-to-2025">DWP income table 2.5</a> · <a href="https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/d7bt">UK CPI</a> · <a href="https://fred.stlouisfed.org/series/EXUSUK">Exchange rates</a>.</p>
    </div>"""

    return dict(zip(keys, (relationship_html, child_html, state_html, uk_html)))


def spending_source_review(through):
    review = read_json(ROOT / "data" / "spending_source_review.json")
    if date.fromisoformat(review["through"]) > through:
        return ""

    def dollars(amount):
        return f"${amount / 1_000:,.0f}K"

    def coverage_cell(group, index):
        row = review["coverage"][group][index]
        amount = f'<small>{dollars(row["median"])}</small>' if row["median"] is not None else ""
        return f'<td class="num">{row["spending"]}/{row["wealth"]}{amount}</td>'

    bands = ("&lt;$5M", "$5M–$10M", "$10M–$20M", "$20M–$50M", "$50M+")
    groups = ("budget_threads", "retirement_updates", "other_posts", "other_comments")
    band_rows = "\n".join(
        f'<tr><th scope="row">{label}</th>' + "".join(coverage_cell(group, index) for group in groups) + "</tr>"
        for index, label in enumerate(bands)
    )
    fits = review["fits"]
    tests = (("all", "None"), ("without_budget_threads", "Budget replies"),
             ("without_retirement_updates", "Retirement updates"), ("without_other_posts", "Other posts"),
             ("without_other_comments", "Other replies"), ("without_largest_thread", "Largest budget thread"))
    fit_rows = "\n".join(
        f'<tr><th scope="row">{label}</th><td class="num">{fits[key]["paired"]:,}</td>'
        f'<td class="num">{dollars(fits[key]["estimates"][1])}</td>'
        f'<td class="num">+{fits[key]["doubling_pct"]:.1f}%</td></tr>'
        for key, label in tests
    )
    high_budget = review["coverage"]["budget_threads"][3]
    high_posts = review["coverage"]["other_posts"][3]
    reported_only = [fit["doubling_pct"] for fit in review["reported_only_fits"].values()]
    return f"""    <div class="exhibit" id="spending-source-review" aria-labelledby="spending-source-title" tabindex="-1">
      <div class="exhibit-cap"><h3 id="spending-source-title">Does the source of a budget change the result?</h3></div>
      <p class="small">A post asking about expensive lifestyles may draw different reports from a retirement update or a standalone budget. The first table compares what households chose to disclose. The second tests how the overall spending curve changes when we leave one type of source out.</p>
      <p class="small"><span data-stat-fixed="Fixed November 27 review. Each household is classified by the source retained for its survey record.">At $20M–$50M in net worth, the {high_budget['spending']} households replying to budget prompts reported median spending of <strong>{dollars(high_budget['median'])}</strong>. The median was <strong>{dollars(high_posts['median'])}</strong> among {high_posts['spending']} spending reports from other standalone posts. One thread explicitly asked about budgets of $500K or more. Households in the same wealth band can also differ in income, location, and family size.</span> <a href="https://www.reddit.com/r/fatFIRE/comments/1n1s3au/">High-spending budget post</a>.</p>
      <div class="table-wrap">
        <table id="spending-source-coverage" aria-label="Spending disclosure among records with net worth and median spending by source and wealth">
          <thead><tr><th scope="col">Net worth</th><th scope="col" class="num">Budget replies</th><th scope="col" class="num">Work exit updates</th><th scope="col" class="num">Other posts</th><th scope="col" class="num">Other replies</th></tr></thead>
          <tbody>{band_rows}</tbody>
        </table>
      </div>
      <p class="small muted" data-stat-fixed="Fixed source audit of households in the main November 27 sample.">In the $20M–$50M row, {high_budget['spending']} of the {high_budget['wealth']} budget replies that reported net worth also gave a spending figure. The dollar amount is the median of the spending figures, shown where there are at least five. We classify each household by the source retained in the survey, including replies to {review['budget_discussions']} posts asking what people spend.</p>
      <div class="table-wrap">
        <table id="spending-source-refits" aria-label="Sensitivity of log-log spending regression to omitted source types">
          <thead><tr><th scope="col">Omitted from fit</th><th scope="col" class="num">Pairs left</th><th scope="col" class="num">Fitted spend at $20M</th><th scope="col" class="num">Rise per doubling of wealth</th></tr></thead>
          <tbody>{fit_rows}</tbody>
        </table>
      </div>
      <p class="small muted"><span data-stat-fixed="Fixed log-log refits of spending on net worth. Each row leaves out the sources identified in the left column.">The fitted estimate at $20M was <strong>{dollars(fits['all']['estimates'][1])}</strong> overall and <strong>{dollars(fits['without_budget_threads']['estimates'][1])}</strong> without budget-thread replies. The largest shift came from dropping other standalone posts, which left {fits['without_other_posts']['paired']} pairs. Across the refits that also excluded flagged plans and liquid-only balances, spending rose about {min(reported_only):.0f}%–{max(reported_only):.0f}% per doubling of net worth.</span> <a href="https://www.reddit.com/r/fatFIRE/comments/rwidbi/">Largest budget thread</a>.</p>
    </div>"""


def home_running_cost_rows(through):
    quotes = read_json(ROOT / "data" / "home_running_costs.json")
    groups = {
        "operating": "Operating costs excluding mortgage payments",
        "mortgage": "Housing payments including the mortgage",
    }
    included = {group: [] for group in groups}
    for quote in quotes:
        posted = date.fromisoformat(quote["date"])
        value, cost, source = quote["value"], quote["annual_cost"], quote["url"]
        if (
            not SOURCE_URL.fullmatch(source)
            or quote["group"] not in groups
            or any(type(amount) is not int or amount <= 0 for amount in (value, cost))
        ):
            raise ValueError(f"Invalid home running-cost quote: {source}")
        if posted <= through:
            included[quote["group"]].append((quote, posted))

    bodies = []
    for group, title in groups.items():
        if not included[group]:
            continue
        body = [
            '<tbody><tr class="cost-group">'
            f'<th scope="rowgroup" colspan="3">{title}</th></tr>'
        ]
        for quote, posted in included[group]:
            value, cost = quote["value"], quote["annual_cost"]
            value_label = (
                f"${value / 1e6:.1f}".removesuffix(".0") + "M"
                if value >= 1_000_000
                else f"${value / 1000:,.0f}K"
            )
            source = html.escape(quote["url"], quote=True)
            source_type = "comment" if "/comment/" in quote["url"] else "post"
            body.append(
                f'<tr><th scope="row">{value_label}<small>{html.escape(quote["home"])}</small></th>'
                f'<td class="num strong">{cost / value:.1%}<small>${cost / 1000:,.0f}K</small></td>'
                f'<td>{html.escape(quote["detail"])} '
                f'<a class="home-cost-source" href="{source}" target="_blank" rel="noopener">'
                f"{posted.year} {source_type}</a></td></tr>"
            )
        body.append("</tbody>")
        bodies.append("\n".join(body))
    return "\n".join(bodies)


def retirement_trajectories(through):
    review = read_json(ROOT / "data" / "retirement_trajectories.json")
    screen = max(
        (s for s in review["screens"] if date.fromisoformat(s["through"]) <= through),
        key=lambda s: s["through"],
    )
    coverage = (
        f"In a broader screen of {screen['histories']:,} repeat-poster histories, {screen['candidates']:,} "
        "had a working report followed by a retired report. The reports were a median "
        f"{screen['median_gap_years']:.1f} years apart. The selected cases below use exit accounts "
        "to locate the transition and illustrate individual decisions. Dollar figures are as originally reported."
    )
    if exit_review := screen.get("exit_review"):
        completed, phased, unclear = (exit_review[k] for k in ("completed", "phased", "unclear"))
        if completed + phased + unclear != screen["candidates"]:
            raise ValueError("Retirement exit review must account for every candidate history.")
        coverage += (
            f" The source review found {completed} reports of completed exits or breaks, "
            f"{phased} business sales with work continuing, and {unclear} plans or unclear cases."
        )
    cases = []
    for case in review["cases"]:
        if date.fromisoformat(case["available_on"]) > through:
            continue
        sources = []
        for source in case["sources"]:
            if not SOURCE_URL.fullmatch(source["url"]):
                raise ValueError(f"Invalid retirement source: {source['url']}")
            url = html.escape(source["url"], quote=True)
            label = html.escape(source["label"])
            sources.append(f'<a href="{url}" target="_blank" rel="noopener">{label}</a>')
        steps = "\n".join(
            '<li>'
            f'<span class="muted">{html.escape(step["label"])}</span>'
            f'<strong>{html.escape(step["figure"])}</strong>'
            f'<p>{html.escape(step["detail"])}</p>'
            '</li>'
            for step in case["steps"]
        )
        cases.append(
            '<article class="retirement-case">\n'
            f'<h4>{html.escape(case["title"])}</h4>\n'
            f'<ol class="retirement-steps small">\n{steps}\n</ol>\n'
            f'<p class="small muted">{" · ".join(sources)}</p>\n'
            '</article>'
        )
    return html.escape(coverage), "\n".join(cases)


def spending_trajectory_tables(review):
    def percent(value):
        return f"{value:+.1f}%".replace("-", "−")

    def linked_amount(point):
        url = point["url"]
        if not SOURCE_URL.fullmatch(url):
            raise ValueError(f"Invalid paired spending source: {url}.")
        low, high = point["spending"]
        if not 0 < low <= high or not math.isfinite(high):
            raise ValueError(f"Invalid spending range for {url}.")
        value = f"${low:,.0f}K" if low == high else f"${low:,.0f}K–${high:,.0f}K"
        return (
            f'<td class="num"><a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener">'
            f'{value}</a><small>{html.escape(point["period"])}</small></td>'
        )

    groups = (
        ("All reviewed pairs", "all"),
        ("Both sources readable", "both_amounts_readable"),
        ("Author left work", "documented_work_exits"),
    )
    totals = []
    for label, key in groups:
        result = review["summaries"][key]
        higher = result["higher_by_over_10_pct"]
        lower = result["lower_by_over_10_pct"]
        uncertain = result["small_or_uncertain_change"]
        if higher + lower + uncertain != result["pairs"]:
            raise ValueError(f"Spending changes must account for all pairs in {key}.")
        first, third = map(percent, result["middle_half_change_pct"])
        totals.append(
            f'<tr><th scope="row">{label}</th><td class="num">{result["pairs"]}</td>'
            f'<td class="num strong">{percent(result["median_change_pct"])}<small>{first} to {third}</small></td>'
            f'<td class="num">{higher}</td><td class="num">{lower}</td><td class="num">{uncertain}</td></tr>'
        )

    public = review["public_pairs"]
    if len(public) != review["summaries"]["both_amounts_readable"]["pairs"]:
        raise ValueError("The publicly readable spending-pair count must match the chart data.")
    sources = [f'<tr>{linked_amount(pair["before"])}{linked_amount(pair["after"])}</tr>' for pair in public]
    return "\n".join(totals), "\n".join(sources)


def retired_spending_check(records):
    reviewed = read_json(ROOT / "data" / "retired_spending_check.json")
    eligible = {r["url"] for r in records if r["work"] == "retired" and r["sp"] and not r.get("plan")}
    sources = {r["url"] for r in reviewed}
    if len(sources) != len(reviewed) or not sources <= eligible:
        raise ValueError("The retired spending check requires distinct sources with actual spending.")
    amounts = [(r["investable"], r["annual_spending"]) for r in reviewed]
    if any(type(value) is not int or value <= 0 for row in amounts for value in row):
        raise ValueError("Invalid balance or spending in the retired spending check.")
    # Compare at 3.3% using whole dollars from the source. Inflation cancels in each ratio.
    below = sum(33 * balance > 1000 * spending for balance, spending in amounts)
    quarter_more = sum(33 * balance >= 1250 * spending for balance, spending in amounts)
    return (
        f"In a separate review of {len(amounts)} households where the poster had retired, {below} spent below the 3.3% benchmark "
        f"and {quarter_more} had room for at least 25% more under that assumption. "
        "The small group leaves the frequency of underspending among retirees unknown."
    )


def escape_velocity_rows():
    rows = []
    for spending in (100, 200, 300, 500, 1000):
        spending_label = "$1M" if spending == 1000 else f"${spending}K"
        targets = [f"{spending / (10 * rate):.2f}".rstrip("0").rstrip(".") for rate in (3, 4, 5)]
        rows.append(
            f'<tr><th scope="row">{spending_label}</th>'
            + "".join(f'<td class="num">${target}M</td>' for target in targets)
            + "</tr>"
        )
    return "\n".join(rows)


def spending_quantiles(through, records):
    review = read_json(ROOT / "data" / "spending_quantiles.json")
    cutoff = date.fromisoformat(review["through"])
    if cutoff > through:
        return ""
    if cutoff != through:
        records = load_inputs(cutoff)[0]["records"]
    sample = [row for row in records if paired(row) and not row.get("plan") and not row.get("liq")]
    if len(sample) != review["sample"]:
        raise ValueError("Spending quantile points do not match the fitted sample size.")

    def dollars(amount):
        return f"${amount:,.0f}K"

    wealth = review["wealth"]
    estimates = review["estimates"]
    x_min, x_max = 61, 544
    y_min, y_max = 14, 256
    nw_low = min(wealth[0], *(row["nw"] for row in sample)) / 1.05
    nw_high = max(wealth[-1], *(row["nw"] for row in sample)) * 1.05
    spend_low = min(125, *(row["sp"] for row in sample)) / 1.05
    spend_high = max(900, *(row["sp"] for row in sample)) * 1.05

    def x(amount):
        return x_min + (x_max - x_min) * math.log(amount / nw_low) / math.log(nw_high / nw_low)

    def y(amount):
        return y_max - (y_max - y_min) * math.log(amount / spend_low) / math.log(spend_high / spend_low)

    grid = []
    for amount in (20, 50, 100, 250, 500, 1000, 2500):
        if not spend_low <= amount <= spend_high:
            continue
        pos = y(amount)
        grid.append(f'<path d="M{x_min} {pos:.2f}H{x_max}" stroke="var(--grid)"/>'
                    f'<text class="tick" x="{x_min - 7}" y="{pos + 4:.2f}" text-anchor="end">{dollars(amount)}</text>')
    for amount in (0.1, 0.3, 1, 3, 10, 20, 50, 100, 300, 1000):
        if not nw_low <= amount <= nw_high:
            continue
        pos = x(amount)
        grid.append(f'<path d="M{pos:.2f} {y_min}V{y_max}" stroke="var(--grid)"/>'
                    f'<text class="tick" x="{pos:.2f}" y="{y_max + 16}" text-anchor="middle">${amount}M</text>')
    legend = ['<span class="legend-item"><span class="legend-dot" style="background:var(--deemph)"></span>Reported budget</span>']
    paths = []
    for index, label, color, dash, border in (
        (1, "Median", "ink", "", "solid"),
        (2, "75th percentile", "accent", "6 4", "dashed"),
        (3, "90th percentile", "regression", "2 4", "dotted"),
    ):
        points = " ".join(f"{x(amount):.2f},{y(row[index]):.2f}" for amount, row in zip(wealth, estimates))
        paths.append(f'<polyline points="{points}" fill="none" stroke="var(--{color})" stroke-width="2.5" '
                     f'stroke-dasharray="{dash or "none"}" stroke-linecap="round"/>')
        legend.append(f'<span class="legend-item"><span class="legend-fit" '
                      f'style="color:var(--{color});border-top-style:{border}"></span>{label}</span>')
    dots = []
    for row in sample:
        label = f'{dollars(row["sp"])} annual spending at ${row["nw"]:,.3g}M net worth'
        url = html.escape(row["url"], quote=True)
        dots.append(
            f'<a href="{url}" target="_blank" rel="noopener" tabindex="-1" data-point-source="" aria-label="{label}. Open source on Reddit in a new tab.">'
            f'<title>{label}</title><circle cx="{x(row["nw"]):.2f}" cy="{y(row["sp"]):.2f}" r="2" fill="var(--deemph)" fill-opacity=".62"/></a>'
        )
    observed = []
    boundaries = (0, 3, 5, 10, 20, 50, math.inf)
    for low, high in zip(boundaries, boundaries[1:]):
        amounts = [row["sp"] for row in sample if low <= row["nw"] < high]
        label = f"${low}M+" if math.isinf(high) else f"${low}M–${high}M" if low else f"Under ${high}M"
        lower, middle, upper = map(dollars, quantiles(amounts, method="inclusive")) if len(amounts) >= 5 else ("–", "–", "–")
        observed.append(f'<tr><th scope="row">{label}</th><td class="num">{len(amounts):,}</td>'
                        f'<td class="num">{middle}</td><td class="num">{lower}–{upper}</td></tr>')
    rows = "\n".join(
        f'<tr><th scope="row">${amount}M</th>'
        + "".join(f'<td class="num">{dollars(value)}</td>' for value in row) + "</tr>"
        for amount, row in zip(wealth, estimates)
    )
    med_rise, high_rise = (100 * (2 ** review["slopes"][i] - 1) for i in (1, 3))
    model_checks = review["context_check"]
    checks = "\n".join(
        f'<tr><th scope="row">{label}</th><td class="num">{result["loss"]:.3f}</td>'
        f'<td class="num">{result["factor"]:.2f}×</td><td class="num">{result["coverage"]:.0%}</td></tr>'
        for key, label in (("wealth", "Net worth"), ("wealth_income", "Net worth and income"),
                           ("context", "Also household type, kids, and local cost of living"))
        for result in (model_checks["models"][key],)
    )
    full_check = review["wealth_fit_checks"]["log"]
    median_error = model_checks["models"]["wealth"]["factor"]
    example_low = dollars(300 / median_error)
    example_high = dollars(300 * median_error)
    _, median_20, _, high_20 = estimates[wealth.index(20)]
    _, median_50, _, high_50 = estimates[wealth.index(50)]
    return f"""    <div class="exhibit" id="spending-quantiles" aria-labelledby="spending-quantiles-title" tabindex="-1">
      <div class="exhibit-cap"><h3 id="spending-quantiles-title">Does the upper end of spending keep rising?</h3></div>
      <p class="small" data-stat-fixed="Fixed November 27 log-log quantile fits using {review['sample']:,} survey households. Drops flagged spending plans and liquid-only net worth.">The fitted median and 90th percentile both rise about <strong>{med_rise:.0f}%</strong> per doubling of net worth ({med_rise:.1f}% and {high_rise:.1f}%, respectively). From $20M to $50M, the median rises from {dollars(median_20)} to {dollars(median_50)}, and the 90th percentile from <strong>{dollars(high_20)} to {dollars(high_50)}</strong>. The dollar gap grows while the 90th percentile stays about {high_50 / median_50:.1f} times the median. The fit has {review['high_sample']} reports at $20M or more and just {review['top_sample']} at $50M or more.</p>
      <div class="legend">{"".join(legend)}</div>
      <div class="point-plot quantile-plot">
        <svg viewBox="0 0 568 302" role="img" aria-label="The reported annual budgets and their fitted median, 75th and 90th percentiles between three and fifty million dollars of net worth. Both axes use log scales.">
          {"".join(grid)}
          {"".join(dots)}
          <g pointer-events="none">{"".join(paths)}</g>
          <text class="axis-title" x="302" y="296" text-anchor="middle">Net worth (log scale)</text>
        </svg>
      </div>
      <div class="table-wrap">
        <table aria-label="Observed budgets in the quantile regression sample">
          <thead><tr><th scope="col">Net worth band</th><th scope="col" class="num">Households</th><th scope="col" class="num">Observed median</th><th scope="col" class="num">Observed middle half</th></tr></thead>
          <tbody>{"".join(observed)}</tbody>
        </table>
      </div>
      <div class="table-wrap">
        <table aria-label="Fitted spending percentiles by net worth, 2026 dollars">
          <thead><tr><th scope="col">Net worth</th><th scope="col" class="num">10th</th><th scope="col" class="num">Median</th><th scope="col" class="num">75th</th><th scope="col" class="num">90th</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
      </div>
      <p class="small muted" data-stat-fixed="Uncertainty comes from 400 household resamples. Predictive checks fit each model on four of five groups and test on the fifth.">These curves describe reported annual spending in 2026 dollars. The slope difference between the median and 90th percentile was small relative to its sampling uncertainty. Allowing slopes to change at $20M barely improved held-out accuracy. Across all {review['sample']} reports, the 10th–90th range from net worth alone contained {full_check['coverage']:.0%} of held-out budgets.</p>
      <h4>How much does knowing more help?</h4>
      <p class="small">How well could we predict a budget we hadn’t seen? Each model predicts the median spending and the range from the 10th to the 90th percentile for a household given its available details. We trained on four groups and tested on the fifth, rotating the test group until every budget had been predicted without using that household’s own spending.</p>
      <div class="table-wrap">
        <table aria-label="Held-out accuracy of three sets of predictors on the same household budgets">
          <thead><tr><th scope="col">Inputs</th><th scope="col" class="num">Quantile loss</th><th scope="col" class="num">Median error factor</th><th scope="col" class="num">10th–90th coverage</th></tr></thead>
          <tbody>{checks}</tbody>
        </table>
      </div>
      <p class="small muted" data-stat-fixed="Fixed five-fold evaluation on the same {model_checks['sample']} households, all with positive income, net worth, and spending. Missing household details have their own categories.">All three models were tested on the same {model_checks['sample']} households. With net worth alone, half of actual budgets were within a factor of {median_error:.2f}× of their predicted median. For a $300K prediction, that factor spans about {example_low} to {example_high}. Coverage is the fraction of actual budgets that landed inside their predicted 10th–90th range. Lower quantile loss means better predictions across the estimated percentiles. The extra details improved accuracy modestly, with slightly lower coverage.</p>
    </div>"""


def load_inputs(through=None):
    root = ROOT / "data"
    original = root / BASELINE.isoformat()
    data, panel, decomp, chubby = (
        read_json(original / f"{key}.json") for key in FILENAMES
    )
    baseline_counts = (
        len(data["records"]),
        sum(map(paired, data["records"])),
        len(panel),
        len(decomp),
        len(chubby),
    )
    if baseline_counts != BASELINE_COUNTS:
        raise ValueError(f"October baseline counts changed: {baseline_counts}")
    attach_investable_assets(data["records"], read_json(original / "investable.json"))
    homes = read_json(root / "primary_home.json")
    attach_primary_homes(data["records"], homes.get(BASELINE.isoformat(), {}))
    real_estate = read_json(root / "real_estate.json")
    attach_real_estate(data["records"], real_estate.get(BASELINE.isoformat(), {}))
    tenure = read_json(root / "housing_tenure.json")
    attach_housing_tenure(data["records"], tenure.get(BASELINE.isoformat(), {}))
    cost_of_living = read_json(root / "cost_of_living.json")
    for rows, name in ((panel, "panel"), (decomp, "decomposition"), (chubby, "chubby")):
        attach_cost_of_living(rows, cost_of_living[name])

    end = BASELINE
    cpi_month = "2026-10"
    sources = {row["url"] for row in data["records"]}
    verification = read_json(root / "mod_verification.json")
    verified_sources = set(verification["fatfire"])
    if not verified_sources <= {source_id(row) for row in data["records"]}:
        raise ValueError("Moderator verification refers to missing r/fatFIRE sources.")
    for row in data["records"]:
        if source_id(row) in verified_sources:
            row["verified"] = True
    for rows, name in ((panel, "panel"), (decomp, "decomposition")):
        for idx in verification[name]:
            if type(idx) is not int or not 0 <= idx < len(rows):
                raise ValueError(
                    f"Moderator verification index out of range in {name}."
                )
            rows[idx]["verified"] = True
    for path in sorted((root / "snapshots").glob("*.json")):
        day = date.fromisoformat(path.stem)
        if through is not None and day > through:
            break
        update = read_json(path)
        first = end + timedelta(days=1)
        if update["from"] != first.isoformat() or first > day:
            raise ValueError(f"{path.name} must continue the snapshot ending {end}.")
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", update["cpi_through"]):
            raise ValueError(f"{path.name} must identify the last CPI month.")
        if not cpi_month <= update["cpi_through"] <= day.isoformat()[:7]:
            raise ValueError(f"{path.name} has an inconsistent CPI month.")
        for row in update["fatfire"]:
            if (
                not row.keys() <= FAT_FIELDS
                or not paired(row)
                or not first.isoformat()[:7] <= row["date"] <= day.isoformat()[:7]
                or not SOURCE_URL.fullmatch(row["url"])
                or row["url"] in sources
                or ("verified" in row and type(row["verified"]) is not bool)
                or row.get("col") not in COL_BANDS | {None}
            ):
                raise ValueError(
                    f"{path.name} contains an invalid or duplicate r/fatFIRE row."
                )
            sources.add(row["url"])
        for row in update["chubbyfire"]:
            if (
                not CHUBBY_FIELDS <= row.keys() <= CHUBBY_FIELDS | {"col"}
                or not paired(row)
                or row.get("col") not in COL_BANDS | {None}
            ):
                raise ValueError(f"{path.name} contains an invalid r/ChubbyFIRE row.")
        attach_primary_homes(update["fatfire"], homes.get(day.isoformat(), {}))
        attach_real_estate(update["fatfire"], real_estate.get(day.isoformat(), {}))
        attach_housing_tenure(update["fatfire"], tenure.get(day.isoformat(), {}))
        data["records"].extend(update["fatfire"])
        chubby.extend(update["chubbyfire"])
        end = day
        cpi_month = update["cpi_through"]
    if through is not None and through != end:
        raise ValueError(f"No dated snapshot ending {through}.")
    attach_income_followup(data["records"], read_json(root / "income_followup.json"), end)
    return data, panel, decomp, chubby, end, cpi_month


def render(through):
    data, panel, decomp, chubby, end, cpi_month = load_inputs(through)
    records = data["records"]
    added_fat = len(records) - BASELINE_COUNTS[0]
    added_chubby = len(chubby) - BASELINE_COUNTS[-1]
    retirement_coverage, retirement_cases = retirement_trajectories(end)
    spending_review = read_json(ROOT / "data" / "spending_trajectories.json")
    spending_changes, spending_sources = spending_trajectory_tables(spending_review)
    spending_summary = spending_review["summaries"]["all"]
    asset_shares = [r["assets"]["investable"] / r["assets"]["total"] for r in records if r.get("assets")]
    categories = [r.get("cat") or {} for r in records if (r["nw"] or 0) >= 10]
    big_ticket = {key: [cat[key] for cat in categories if cat.get(key, 0) > 0] for key in ("travel", "kids", "charity")}
    henry_tables, henry_points = henry_household_tables(records, end)
    values = {
        "DATA": script_json(data),
        "PANEL": script_json(panel),
        "DECOMP": script_json(decomp),
        "CHUBBY": script_json(chubby),
        "COUNT_RECORDS": f"{len(records):,}",
        "COUNT_PAIRED": f"{sum(map(paired, records)):,}",
        "COUNT_CHUBBY_PAIRED": f"{len(chubby):,}",
        "COUNT_CHUBBY_ALL": f"{BASELINE_CHUBBY_TOTAL + added_chubby:,}",
        "COUNT_VERIFIED": f"{sum(row.get('verified') is True for row in records):,}",
        "FORUM_HOUSEHOLDS": forum_household_tables(),
        "HENRY_HOUSEHOLDS": henry_tables,
        "HENRY_POINTS": script_json(henry_points),
        "US_POPULATION_BENCHMARK": us_population_benchmark(end),
        "US_SPENDING_BENCHMARK": us_spending_benchmark(end),
        **household_followup(end),
        "SPENDING_SOURCE_REVIEW": spending_source_review(end),
        "SPENDING_QUANTILES": spending_quantiles(end, records),
        "HOME_RUNNING_COST_ROWS": home_running_cost_rows(end),
        "RETIREMENT_COVERAGE": retirement_coverage,
        "RETIREMENT_CASES": retirement_cases,
        "SPENDING_TRAJECTORY_DATE": readable(date.fromisoformat(spending_review["reviewed_on"])),
        "SPENDING_TRAJECTORY_SCREENED": str(spending_review["screened"]),
        "SPENDING_TRAJECTORY_COUNT": str(spending_summary["pairs"]),
        "SPENDING_TRAJECTORY_MEDIAN": f"{spending_summary['median_change_pct']:.1f}%",
        "SPENDING_TRAJECTORY_YEARS": f"{spending_summary['median_years_apart']:.1f}",
        "SPENDING_TRAJECTORY_CHANGES": spending_changes,
        "SPENDING_TRAJECTORY_SOURCES": spending_sources,
        "SPENDING_TRAJECTORY_POINTS": script_json(spending_review["public_pairs"]),
        "SPENDING_TRAJECTORY_PUBLIC_COUNT": str(len(spending_review["public_pairs"])),
        "RETIRED_SPENDING_CHECK": retired_spending_check(records),
        "ESCAPE_VELOCITY_ROWS": escape_velocity_rows(),
        "INVESTABLE_MEDIAN_SHARE": f"{median(asset_shares):.0%}",
        "COUNT_INVESTABLE_SHARES": f"{len(asset_shares):,}",
        "BIG_TICKET_TRAVEL_MEDIAN": f"${median(big_ticket['travel']):,.0f}K",
        "COUNT_BIG_TICKET_TRAVEL": f"{len(big_ticket['travel']):,}",
        "BIG_TICKET_KIDS_MEDIAN": f"${median(big_ticket['kids']):,.0f}K",
        "COUNT_BIG_TICKET_KIDS": f"{len(big_ticket['kids']):,}",
        "COUNT_BIG_TICKET_CHARITY": f"{len(big_ticket['charity']):,}",
        "REPORT_MONTH": "November 2026" if end == BASELINE else end.strftime("%B %Y"),
        "REPORT_END": readable(end),
    }
    if end > BASELINE:
        cpi_label = date.fromisoformat(cpi_month + "-01").strftime("%B %Y")
        values["REFRESH_METHOD"] = (
            "<li><strong>Household refresh.</strong> For both forums, the archive posts and "
            "comments in each new window were screened for a net-worth amount and spending "
            "language. The review kept accounts that gave their own current net worth and "
            "annual spending or a specific retirement budget. Previously counted accounts "
            "were skipped, and new accounts found in both forums were counted in r/fatFIRE. "
            f"The additions through {readable(end)} (UTC) total {added_fat:,} r/fatFIRE "
            f"households and {added_chubby:,} r/ChubbyFIRE households. Interactive household "
            "results include the source review. Fixed findings, including the original luxury, "
            "repeat-poster and migration analyses, use the samples stated with each result. "
            f"The latest CPI observation is {cpi_label}.</li>"
        )
    else:
        values["REFRESH_METHOD"] = ""
    template = (ROOT / "report.html").read_text(encoding="utf-8")
    return TOKEN.sub(lambda match: values[match[1]], template)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--through", type=date.fromisoformat, help="default: latest snapshot"
    )
    parser.add_argument("--output", type=Path, default=ROOT / "public/index.html")
    parser.add_argument(
        "--check", action="store_true", help="verify the generated file is current"
    )
    args = parser.parse_args()
    expected = render(args.through).encode("utf-8")
    if args.check:
        if not args.output.is_file() or args.output.read_bytes() != expected:
            parser.exit(
                1,
                f"{args.output} is stale. Regenerate it with {Path(__file__).name}.\n",
            )
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=args.output.parent, delete=False) as temp:
            temp_path = Path(temp.name)
            try:
                temp.write(expected)
                temp.close()
                temp_path.chmod(0o644)
                temp_path.replace(args.output)
            finally:
                temp_path.unlink(missing_ok=True)
    print(f"{'Verified' if args.check else 'Built'} {args.output}")


if __name__ == "__main__":
    main()
