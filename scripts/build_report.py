"""Build the self-contained report from dated, reviewed snapshots without network access."""

import argparse
import html
import json
import re
from datetime import date, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
BASELINE = date(2026, 10, 31)
FILENAMES = ("data", "panel", "decomp", "chubby")
BASELINE_COUNTS = (2181, 1039, 274, 238, 619)
BASELINE_CHUBBY_TOTAL = 999
CHUBBY_FIELDS = {"nw", "sp", "inc", "rel", "kids", "work"}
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
            ):
                raise ValueError(
                    f"{path.name} contains an invalid or duplicate r/fatFIRE row."
                )
            sources.add(row["url"])
        for row in update["chubbyfire"]:
            if row.keys() != CHUBBY_FIELDS or not paired(row):
                raise ValueError(f"{path.name} contains an invalid r/ChubbyFIRE row.")
        data["records"].extend(update["fatfire"])
        chubby.extend(update["chubbyfire"])
        end = day
        cpi_month = update["cpi_through"]
    if through is not None and through != end:
        raise ValueError(f"No dated snapshot ending {through}.")
    return data, panel, decomp, chubby, end, cpi_month


def render(through):
    data, panel, decomp, chubby, end, cpi_month = load_inputs(through)
    records = data["records"]
    added_fat = len(records) - BASELINE_COUNTS[0]
    added_chubby = len(chubby) - BASELINE_COUNTS[-1]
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
        values["REFRESH_NOTE"] = f'<p class="small muted">{html.escape(note)}</p>'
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
