r"""Convert official Maryland SBE 1994 election results to OpenElections format.

The 1994 archive has the same block-structured county dump files as the 1998/1996 cycles:

  https://elections.maryland.gov/elections/archive/1994/results_1994/paall.csv  (primary)
  https://elections.maryland.gov/elections/archive/1994/results_1994/gaall.csv  (general)

Each block is: a header row ('Office - Vote For ... - <party> Candidate(s)' in the primary,
'Office - Vote For ...' in the general), then a row of candidate names (suffix ' Winner' marks
the winner; general names end with ' (Democratic)' etc., write-ins carry a '(Write-in)' prefix),
then one row per county with votes aligned to the candidate columns. Counties appear as
"Prince George`s" / "St. Mary`s" (backtick) / "Baltimore " (the county, vs "Baltimore City").
Blocks may repeat with a '<strong>Continued</strong>' line before the repeated header when the
office's table overflows (more candidates); for the 1994 Governor / Lt. Governor office the
primary tabulates the two offices separately and the second block carries the Lieutenant
Governor candidates.

Outputs (OpenElections MD conventions):
  19940913__md__primary__county.csv    county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day
  19941108__md__general__county.csv    county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day

Notes:
  * County totals only — early_voting/mail/provisional are blank and counts go in the
    election_day column.
  * Covered offices: Governor / Lt. Governor, Comptroller, Attorney General, U.S. Senator,
    Representative in Congress (8 congressional districts), State Senator (districts "01".."47"),
    House of Delegates (districts and A/B/C subdistricts), and Judge of the Circuit Court (by
    judicial circuit; in the primary each circuit appears per party — judicial candidates
    cross-file — and in the general as "(Both Parties)" nonpartisan rows). No statewide ballot
    questions existed in 1994 and no appellate retention races were up; county-level local
    offices (sheriff, county council, board of education, etc.) were never published for 1994.
  * Source quirks handled:
      - The primary's Lt. Governor votes are a separate table: the second "Governor / Lt.
        Governor" block for the Democratic party (marked "<strong>Continued</strong>") holds the
        Lt. Governor candidates (Melvin A. Steinberg) and is re-labelled office "Lt. Governor".
      - The unopposed Republican Lt. Governor primary (Paul H. Rappaport) was never published —
        neither in the dump nor on the pagov.html page — so the R lt-gov primary is missing.
      - One block's party column is "NONE" (House of Delegates Legislative District 08), mapped
        to "NON".
  * Party labels are normalized: Democratic -> DEM, Republican -> REP, Both Parties -> BOT,
    Independent -> IND, Natural-Law -> NAT, Nonpartisan/NONE -> NON, Libertarian -> LIB,
    Reform -> REF, Taxpayers -> TXP, Other -> OTH. The "(Write-in) " prefix is stripped (the
    candidate name is kept); the source's "Winner" suffix is dropped.

Usage: python3 -I md_1994_results.py [src_dir] [out_dir]
"""

import csv
import os
import re
import sys
import collections

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/md1994dl"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/Users/dwillis/code/openelections-data-md/1994"

COUNTY_MAP = {
    "Allegany": "Allegany", "Anne Arundel": "Anne Arundel", "Baltimore City": "Baltimore City",
    "Baltimore": "Baltimore County", "Calvert": "Calvert", "Caroline": "Caroline",
    "Carroll": "Carroll", "Cecil": "Cecil", "Charles": "Charles", "Dorchester": "Dorchester",
    "Frederick": "Frederick", "Garrett": "Garrett", "Harford": "Harford", "Howard": "Howard",
    "Kent": "Kent", "Montgomery": "Montgomery", "Prince George`s": "Prince George's",
    "Queen Anne`s": "Queen Anne's", "St. Mary`s": "St. Mary's", "Somerset": "Somerset",
    "Talbot": "Talbot", "Washington": "Washington", "Wicomico": "Wicomico",
    "Worcester": "Worcester",
}

PARTY_MAP = {"Democratic": "DEM", "Republican": "REP", "Both Parties": "BOT",
             "Independent": "IND", "Natural-Law": "NAT", "Nonpartisan": "NON",
             "NONE": "NON", "Libertarian": "LIB", "Reform": "REF", "Taxpayers": "TXP",
             "Other": "OTH"}

county_order = {name: i for i, name in enumerate(
    ["Allegany", "Anne Arundel", "Baltimore City", "Baltimore County", "Calvert", "Caroline",
     "Carroll", "Cecil", "Charles", "Dorchester", "Frederick", "Garrett", "Harford", "Howard",
     "Kent", "Montgomery", "Prince George's", "Queen Anne's", "St. Mary's", "Somerset",
     "Talbot", "Washington", "Wicomico", "Worcester"])}

PARTY_RE = r"(Democratic|Republican|Both Parties|Independent|Natural-Law|Nonpartisan|NONE|Libertarian|Reform|Taxpayers|Other)"


def clean(s):
    return s.strip()


def votes_int(s):
    s = clean(s)
    return int(float(s)) if s else 0


DISTRICT_RE = re.compile(r"(Congressional District|Legislative District|District|Judicial Circuit): (\d+[A-Z]?)")


def parse_dump(fn):
    """Rows: (county, office, district, party, candidate, votes). The Governor / Lt. Governor
    office's second per-party block (primary) is the separately-tabulated Lt. Governor race."""
    rows = list(csv.reader(open(f"{SRC}/{fn}", encoding="cp1252")))
    out = []
    i = 0
    seen_gov_family = set()
    headers = 0
    while i < len(rows):
        r = rows[i]
        if r and clean(r[0]) and "Vote For" in r[0] and clean(r[1] if len(r) > 1 else "") == "":
            headers += 1
            header = clean(r[0])
            office = clean(header.split(" - Vote For")[0])
            district = ""
            m = DISTRICT_RE.search(header)
            if m:
                district = m.group(2)
            party = ""
            m = re.search(rf"- {PARTY_RE} (Candidate\(s\)|Votes)$", header)
            if m:
                party = PARTY_MAP[m.group(1)]
            if "Governor / Lt. Governor" in office:
                if party in seen_gov_family:
                    office = "Lt. Governor"     # separately-tabulated Lt. Governor table
                else:
                    seen_gov_family.add(party)
            # candidate row; skip any continuation label rows (empty first cell, used by the
            # 1996 equivalent format between candidate and county rows)
            i += 1
            cands = [clean(c) for c in rows[i][1:]]
            i += 1
            while i < len(rows) and rows[i] and clean(rows[i][0]) == "" and any(clean(c) for c in rows[i][1:]):
                i += 1
            while i < len(rows) and rows[i] and clean(rows[i][0]):
                county = COUNTY_MAP.get(clean(rows[i][0]))
                if county is None:
                    # one pseudo-jurisdiction row exists: "SBE" (0 votes) under the LD 08
                    # "NONE"-party block in the primary; skip it
                    print(f"    skipping pseudo-county row {clean(rows[i][0])!r}")
                    i += 1
                    continue
                out.extend((county, office, district, party, cand, votes_int(votes))
                           for cand, votes in zip(cands, rows[i][1:]) if cand)
                i += 1
        else:
            i += 1
    print(f"  {fn}: parsed {headers} blocks, {len(out)} rows")
    return out


def name_fix(cand):
    """Strip '(Write-in) ' prefix, trailing '(Party)' parenthetical and ' Winner'."""
    c = re.sub(r"^\(Write-in\)\s+", "", cand)
    c = re.sub(r"\s*\([^)]*\)", "", c)      # trailing '(Democratic)' etc.
    c = re.sub(r"\s+Winner\s*$", "", c)
    return c.strip()


def split_party(rows):
    """Extract the party from the candidate name's parenthetical (general rows) BEFORE
    stripping it from the name; keep the header-derived party (primary rows)."""
    out = []
    for c, o, d, p, n, v in rows:
        m = re.search(rf"\({PARTY_RE}\)\s*(Winner)?\s*$", n)
        p2 = PARTY_MAP[m.group(1)] if m else p
        out.append((c, o, d, p2, name_fix(n), v))
    return out


print("parsing primary results...")
prim = parse_dump("paall.csv")
print("parsing general results...")
gen = parse_dump("gaall.csv")
prim = split_party(prim)
gen = split_party(gen)


def check(rows, label):
    keys = collections.Counter((r[0], r[1], r[2], r[3], r[4]) for r in rows)
    dups = {k: v for k, v in keys.items() if v > 1}
    if dups:
        print(f"  WARNING {label}: {len(dups)} duplicate keys, e.g. {list(dups.items())[:3]}")
    else:
        print(f"  {label}: no duplicate keys")


check(prim, "primary")
check(gen, "general")

print("\n-- validation: candidate sums vs the per-office HTML pages' Total rows")
import subprocess

HTML_BASE = "https://elections.maryland.gov/elections/archive/1994/results_1994/"
OFFICE_PAGES = {
    "primary": {"Governor / Lt. Governor": "pagov.html", "Lt. Governor": "pagov.html",
                "Comptroller": "pacmp.html", "Attorney General": "paatg.html",
                "U.S. Senator": "pasen.html"},
    "general": {"Governor / Lt. Governor": "gagov.html", "Comptroller": "gacmp.html",
                "Attorney General": "gaatg.html", "U.S. Senator": "gasen.html"},
}


def html_totals(fn):
    raw = subprocess.run(["curl", "-s", HTML_BASE + fn], capture_output=True, timeout=120
                         ).stdout.decode("cp1252", "replace")
    txt = re.sub(r"<[^>]+>", "|", raw)
    txt = re.sub(r"\|{2,}", "|", txt)
    lines = [l.strip(" |").replace(",", "").replace("\r", "") for l in txt.split("\n") if l.strip(" |")]
    totals = []
    for n, l in enumerate(lines):
        if l == "Total" and n + 1 < len(lines):
            nums = []
            j = n + 1
            while j < len(lines):
                if lines[j] == "":
                    j += 1            # the page interleaves empty lines between cells
                    continue
                if re.fullmatch(r"\d+", lines[j]):
                    nums.append(int(lines[j]))
                    j += 1
                else:
                    break
            totals.append(nums)
    return totals


for label, data in [("primary", prim), ("general", gen)]:
    # group offices by the page that publishes them (the pagov page holds both the separate
    # Governor and Lt. Governor tables in the primary)
    page_offices = collections.defaultdict(list)
    for office, page in OFFICE_PAGES[label].items():
        page_offices[page].append(office)
    for page, offices in sorted(page_offices.items()):
        # the page holds one table per district/party, each ending in a Total row whose numbers
        # are the per-candidate totals; compare the multiset of per-candidate sums
        expected = sorted(x for t in html_totals(page) for x in t)
        our = collections.Counter()
        for c, o, d, p, n, v in data:
            if o in offices:
                our[(d, p, n)] += v
        ours = sorted(our.values())
        if len(expected) != len(ours):
            print(f"   {label} {page}: page has {len(expected)} candidate totals, we have {len(ours)}")
            continue
        if sorted(expected) == ours:
            print(f"   {label} {page} ({', '.join(offices)}): {len(ours)} candidate totals match the published page")
        else:
            diff = sorted(set(ours) - set(expected)), sorted(set(expected) - set(ours))
            print(f"   MISMATCH {label} {page}: totals differ; ours-only={diff[0][:3]} page-only={diff[1][:3]}")

print("\nwriting outputs...")
header = ["county", "office", "district", "party", "candidate", "votes",
          "early_voting", "mail", "provisional", "election_day"]

if not os.path.exists(OUT):
    os.makedirs(OUT)

key = lambda r: (county_order[r[0]], r[1], r[2], r[3], r[4])
for label, fname, rows in [("primary", "19940913__md__primary__county.csv", prim),
                           ("general", "19941108__md__general__county.csv", gen)]:
    with open(f"{OUT}/{fname}", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows((r[0], r[1], r[2], r[3], r[4], r[5], "", "", "", r[5])
                    for r in sorted(rows, key=key))
print("done")
