"""Build the self-contained report from dated, reviewed snapshots without network access."""

import argparse
import html
import json
import math
import re
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile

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
          <thead><tr><th scope="col">Percentile</th><th scope="col">All U.S. families</th><th scope="col">Couples with children</th></tr></thead>
          <tbody>{scf_rows}</tbody>
        </table>
      </div>
      <p class="small muted"><span data-stat-fixed="Fixed federal benchmark. The table uses survey weights and pools the five spending imputations.">The {scf['year']} Survey of Consumer Finances asks families about annual spending including one-off purchases and excluding rent, mortgage payments, and retirement contributions. The table uses {scf['families'][0]:,} interviewed families, with {scf['families'][1]:,} classified as couples with children. Apply the cutoffs to spending measured on that basis.</span> <a href="https://www.federalreserve.gov/econres/scfindex.htm">Federal Reserve data</a> · <a href="https://www.federalreserve.gov/econres/notes/feds-notes/measuring-spending-in-the-survey-of-consumer-finances-20261009.html">Spending definition</a>.</p>
      <p class="small"><span data-stat-fixed="Two selected four-person New Jersey households. Figures are in 2026 dollars after removing the stated mortgage line where applicable.">One family tracked about <strong>{earlier} in 2026 dollars</strong> in a year with no mortgage. It falls between the 95th and 99th percentiles for couples with children on the federal scale. A second family's budget was about <strong>{later} after removing its mortgage</strong>, above the 99th-percentile cutoff. These are approximate comparisons for two itemized budgets.</span> <a href="https://www.reddit.com/r/fatFIRE/comments/18vf3m3/">2023 ledger</a> · <a href="https://www.reddit.com/r/fatFIRE/comments/1n1s3au/comment/nb4po4a/">2025 budget</a>.</p>
      <div class="table-wrap">
        <table id="us-spending-bills" aria-label="Selected household bills compared with national Consumer Expenditure Survey averages">
          <thead><tr><th scope="col">Annual bill</th><th scope="col">U.S. mean</th><th scope="col">2023</th><th scope="col">2025</th></tr></thead>
          <tbody>{ce_rows}</tbody>
        </table>
      </div>
      <p class="small muted"><span data-stat-fixed="Fixed comparison of two household reports and national BLS category means.">In the same two budgets, food and property taxes were much higher than the national means, while vehicle insurance was close. The national food and vehicle insurance averages are for married couples with children, who averaged four people. The property-tax average uses homeowners of all family sizes. All amounts use 2026 prices.</span> <a href="https://fred.stlouisfed.org/release/tables?eid=1199724&amp;rid=479">BLS family expenditures</a> · <a href="https://fred.stlouisfed.org/series/CXU220211LB1702M">BLS homeowner property taxes</a>.</p>
    </div>"""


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
      <p class="small"><span data-stat-fixed="Fixed November 27 review. Each household is classified by the source retained for its survey record.">At $20M–$50M in net worth, the {high_budget['spending']} households replying to budget prompts reported median spending of <strong>{dollars(high_budget['median'])}</strong>. The median was <strong>{dollars(high_posts['median'])}</strong> among {high_posts['spending']} spending reports from other standalone posts. One thread explicitly asked about budgets of $500K or more. Households in the same wealth band can also differ in income, location, and family size.</span> <a href="https://www.reddit.com/r/fatFIRE/comments/1n1s3au/">High-spending budget prompt</a>.</p>
      <div class="table-wrap">
        <table id="spending-source-coverage" aria-label="Spending disclosure among records with net worth and median spending by source and wealth">
          <thead><tr><th scope="col">Net worth</th><th scope="col">Budget replies</th><th scope="col">Work exit updates</th><th scope="col">Other posts</th><th scope="col">Other replies</th></tr></thead>
          <tbody>{band_rows}</tbody>
        </table>
      </div>
      <p class="small muted" data-stat-fixed="Fixed source audit of households in the main November 27 sample.">Each cell shows how many households gave their spending out of those giving net worth. The dollar amount is the median where at least five gave spending. We identified replies in {review['budget_discussions']} threads asking for spending figures and standalone posts about a household’s own work exit or life afterward. These are disclosure rates within the assembled survey.</p>
      <div class="table-wrap">
        <table id="spending-source-refits" aria-label="Sensitivity of log-log spending regression to omitted source types">
          <thead><tr><th scope="col">Omitted from fit</th><th scope="col">Pairs left</th><th scope="col">Fitted spend at $20M</th><th scope="col">Rise per doubling of wealth</th></tr></thead>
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


def spending_quantiles(through):
    review = read_json(ROOT / "data" / "spending_quantiles.json")
    if date.fromisoformat(review["through"]) > through:
        return ""

    def dollars(amount):
        return f"${amount:,.0f}K"

    wealth = review["wealth"]
    estimates = review["estimates"]
    x_min, x_max = 56, 446
    y_min, y_max = 14, 174

    def x(amount):
        return x_min + (x_max - x_min) * math.log(amount / wealth[0]) / math.log(wealth[-1] / wealth[0])

    def y(amount):
        return y_max - (y_max - y_min) * math.log(amount / 125) / math.log(900 / 125)

    grid = []
    for amount in (125, 250, 500, 900):
        pos = y(amount)
        grid.append(f'<path d="M{x_min} {pos:.2f}H{x_max}" stroke="var(--grid)"/>'
                    f'<text class="tick" x="{x_min - 7}" y="{pos + 4:.2f}" text-anchor="end">{dollars(amount)}</text>')
    for amount in (3, 5, 10, 20, 50):
        pos = x(amount)
        grid.append(f'<path d="M{pos:.2f} {y_min}V{y_max}" stroke="var(--grid)"/>'
                    f'<text class="tick" x="{pos:.2f}" y="{y_max + 16}" text-anchor="middle">${amount}M</text>')
    legend, paths = [], []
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
    _, median_20, _, high_20 = estimates[wealth.index(20)]
    _, median_50, _, high_50 = estimates[wealth.index(50)]
    return f"""    <div class="exhibit" id="spending-quantiles" aria-labelledby="spending-quantiles-title" tabindex="-1">
      <div class="exhibit-cap"><h3 id="spending-quantiles-title">Does the upper end of spending keep rising?</h3></div>
      <p class="small" data-stat-fixed="Fixed November 27 log-log quantile fits using {review['sample']:,} survey households. Drops flagged spending plans and liquid-only net worth.">The fitted median and 90th percentile both rise about <strong>{med_rise:.0f}%</strong> per doubling of net worth ({med_rise:.1f}% and {high_rise:.1f}%, respectively). From $20M to $50M, the median rises from {dollars(median_20)} to {dollars(median_50)}, and the 90th percentile from <strong>{dollars(high_20)} to {dollars(high_50)}</strong>. The dollar gap grows while the 90th percentile stays about {high_50 / median_50:.1f} times the median. The fit has {review['high_sample']} reports at $20M or more and just {review['top_sample']} at $50M or more.</p>
      <div class="legend">{"".join(legend)}</div>
      <div class="point-plot quantile-plot">
        <svg viewBox="0 0 470 214" role="img" aria-label="Median, 75th and 90th percentile annual spending from three to fifty million dollars in net worth. Log scales on both axes.">
          {"".join(grid)}
          {"".join(paths)}
          <text class="axis-title" x="251" y="208" text-anchor="middle">Net worth (log scale)</text>
        </svg>
      </div>
      <div class="table-wrap">
        <table aria-label="Fitted spending percentiles by net worth, 2026 dollars">
          <thead><tr><th scope="col">Net worth</th><th scope="col" class="num">10th</th><th scope="col" class="num">Median</th><th scope="col" class="num">75th</th><th scope="col" class="num">90th</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
      </div>
      <p class="small muted" data-stat-fixed="Uncertainty comes from 400 household resamples. Predictive checks fit each model on four of five groups and test on the fifth.">These curves describe reported annual spending in 2026 dollars. The slope difference between the median and 90th percentile was small relative to its sampling uncertainty. Allowing slopes to change at $20M barely improved held-out accuracy. Across all {review['sample']} reports, the 10th–90th range from net worth alone contained {full_check['coverage']:.0%} of held-out budgets.</p>
      <h4>How much does knowing more help?</h4>
      <div class="table-wrap">
        <table aria-label="Held-out accuracy of three sets of predictors on the same household budgets">
          <thead><tr><th scope="col">Inputs</th><th scope="col" class="num">Quantile loss</th><th scope="col" class="num">Median error factor</th><th scope="col" class="num">10th–90th coverage</th></tr></thead>
          <tbody>{checks}</tbody>
        </table>
      </div>
      <p class="small muted" data-stat-fixed="Fixed five-fold evaluation on the same {model_checks['sample']} households, all with positive income, net worth, and spending. Missing household details have their own categories.">All three models were tested on the same {model_checks['sample']} households with income. Lower loss on the log scale means better quantile estimates. An error factor of 1.34× means half the actual budgets were within a factor of 1.34 in either direction of the fitted median. The extra details improved accuracy modestly, with slightly lower coverage of the middle 80% range.</p>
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
        "US_POPULATION_BENCHMARK": us_population_benchmark(end),
        "US_SPENDING_BENCHMARK": us_spending_benchmark(end),
        "SPENDING_SOURCE_REVIEW": spending_source_review(end),
        "SPENDING_QUANTILES": spending_quantiles(end),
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
        note = (
            f"The interactive charts and tables include {added_fat:,} additional r/fatFIRE "
            f"households and {added_chubby:,} additional r/ChubbyFIRE households through "
            f"{readable(end)} (UTC). The interactive household results reflect the source review. "
            "The written findings and the luxury, repeat-poster and migration analyses describe "
            "the original survey unless a different cutoff is given. "
            f"The latest CPI observation in this release is {cpi_label}."
        )
        values["REFRESH_NOTE"] = (
            '<p class="small muted" data-stat-fixed="This note describes the published data snapshot.">'
            f"{html.escape(note)}</p>"
        )
        values["REFRESH_METHOD"] = (
            "<li><strong>Household refresh.</strong> For both forums, the archive posts and "
            "comments in each new window were screened for a net-worth amount and spending "
            "language. The review kept accounts that gave their own current net worth and "
            "annual spending or a specific retirement budget. Previously counted accounts "
            "were skipped, and new accounts found in both forums were counted in r/fatFIRE. "
            "The resulting comparisons combine the original sample with these additional "
            "paired observations.</li>"
        )
    else:
        values["REFRESH_NOTE"] = ""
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
