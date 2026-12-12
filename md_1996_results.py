r"""Convert official Maryland SBE 1996 election results to OpenElections format.

Same block-structured county dumps as the 1998 cycle:

  https://elections.maryland.gov/elections/archive/1996/results_1996/prepaa.csv  (primary)
  https://elections.maryland.gov/elections/archive/1996/results_1996/pregaa.csv  (general)

Each block is: a header row ('Office - Vote For ... - <party> Candidate(s)' in the primary,
'Office - Vote For ...' in the general), then a row of candidate names (suffix ' Winner' marks
the winner; general names end with ' (Democratic)' etc., write-ins carry a '(Write-in)' prefix),
then one row per county with votes aligned to the candidate columns. Counties appear as
"Prince George`s" / "St. Mary`s" (backtick) / "Baltimore " (the county, vs "Baltimore City").

Outputs (OpenElections MD conventions):
  19960305__md__primary__county.csv    county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day
  19961105__md__general__county.csv    county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day

Notes:
  * County totals only — early_voting/mail/provisional are blank and counts go in the
    election_day column.
  * Covered offices: President and Vice President of the United States, Representative in
    Congress (by congressional district), Judge of the Circuit Court (by judicial circuit;
    multiple judge seats per circuit and, in the primary, each circuit appears per party —
    judicial candidates cross-file), and the 1996 presidential preference's convention-delegate
    races (Female/Male Delegates and Alternate to the Democratic National Convention and
    Delegates to the Republican National Convention, by congressional district). No statewide
    ballot questions existed in 1996 and no appellate retention races were up; gubernatorial
    and legislative offices were not on the 1996 ballot, and county-level local offices were
    never published for this cycle.
  * The general president ballot carries 15 candidate pairs/entries, mostly minor parties with
    zero votes in some counties.
  * The convention-delegate blocks carry a second label row (empty first cell) between the
    candidate row and the county rows, naming the presidential candidate each delegate slate
    is pledged to; those labels are skipped (they are captured in the source, not the output).
  * Party labels are normalized: Democratic -> DEM, Republican -> REP, Both Parties -> BOT,
    Independent -> IND, Natural-Law -> NAT. The "(Write-in) " prefix is stripped (the candidate
    name itself is kept, e.g. "Jacqueline Crabtree/Frankie Wayne Jackson" for the governor
    write-in pair); the source's "Winner" suffix is dropped.
  * Winner flags: the dump marks winners by name suffix only; they are discarded (the OpenElections
    format has no winner column).

Usage: python3 -I md_1996_results.py [src_dir] [out_dir]
"""

import csv
import os
import re
import sys
import collections

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/md1996dl"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/Users/dwillis/code/openelections-data-md/1996"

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
             "Libertarian": "LIB", "Reform": "REF", "Taxpayers": "TXP", "Other": "OTH"}

county_order = {name: i for i, name in enumerate(
    ["Allegany", "Anne Arundel", "Baltimore City", "Baltimore County", "Calvert", "Caroline",
     "Carroll", "Cecil", "Charles", "Dorchester", "Frederick", "Garrett", "Harford", "Howard",
     "Kent", "Montgomery", "Prince George's", "Queen Anne's", "St. Mary's", "Somerset",
     "Talbot", "Washington", "Wicomico", "Worcester"])}


def clean(s):
    return s.strip()


def votes_int(s):
    s = clean(s)
    return int(float(s)) if s else 0


DISTRICT_RE = re.compile(r"(Congressional District|Legislative District|District|Judicial Circuit): (\d+[A-Z]?)")


def parse_dump(fn):
    """Rows: (county, office, district, party, candidate, votes)."""
    rows = list(csv.reader(open(f"{SRC}/{fn}", encoding="cp1252")))
    out = []
    i = 0
    headers = 0
    while i < len(rows):
        r = rows[i]
        if r and clean(r[0]) and "Vote For" in r[0] and clean(r[1] if len(r) > 1 else "") == "":
            headers += 1
            header = clean(r[0])
            office = clean(header.split(" - Vote For")[0])
            office = re.sub(r"\s+\d+$", "", office)      # "Comptroller 005" -> "Comptroller"
            district = ""
            m = DISTRICT_RE.search(header)
            if m:
                district = m.group(2)
            party = ""
            m = re.search(r"- (Democratic|Republican|Both Parties|Independent|Natural-Law|Nonpartisan|Libertarian|Reform|Taxpayers|Other)"
                          r" (Candidate\(s\)|Votes)$", header)
            if m:
                party = PARTY_MAP[m.group(1)]
            # candidate row; some blocks (the 1996 convention-delegate races) carry a second
            # label row with an empty first cell, listing the presidential candidate each
            # delegate slate is pledged to — skip such rows, then read the county rows
            i += 1
            cands = [clean(c) for c in rows[i][1:]]
            i += 1
            while i < len(rows) and rows[i] and clean(rows[i][0]) == "" and any(clean(c) for c in rows[i][1:]):
                i += 1
            while i < len(rows) and rows[i] and clean(rows[i][0]):
                county = COUNTY_MAP[clean(rows[i][0])]
                for cand, votes in zip(cands, rows[i][1:]):
                    if not cand:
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


print("parsing primary results...")
prim = parse_dump("prepaa.csv")
print("parsing general results...")
gen = parse_dump("pregaa.csv")

def split_party(rows):
    """Extract the party from the candidate name's parenthetical (general rows) BEFORE
    stripping it from the name; keep the header-derived party (primary rows)."""
    out = []
    for c, o, d, p, n, v in rows:
        m = re.search(r"\((Democratic|Republican|Both Parties|Independent|Natural-Law|Nonpartisan|Libertarian|Reform|Taxpayers|Other)\)\s*(Winner)?\s*$", n)
        p2 = PARTY_MAP[m.group(1)] if m else p
        out.append((c, o, d, p2, name_fix(n), v))
    return out


prim = split_party(prim)
gen = split_party(gen)

# sanity: no duplicate (county, office, district, party, candidate) keys
def check(rows, label):
    keys = collections.Counter((r[0], r[1], r[2], r[3], r[4]) for r in rows)
    dups = {k: v for k, v in keys.items() if v > 1}
    if dups:
        print(f"  WARNING {label}: {len(dups)} duplicate keys, e.g. {list(dups.items())[:3]}")
    else:
        print(f"  {label}: no duplicate keys")


check(prim, "primary")
check(gen, "general")

print("\n-- validation: county sums vs the per-office HTML pages' Total rows")
# fetch/parse the published HTML totals for each office
import urllib.request

HTML_BASE = "https://elections.maryland.gov/elections/archive/1996/results_1996/"
OFFICE_PAGES = {
    "general": {"President and Vice President of the United States": "pregapre.html",
                "Representative in Congress": "pregarep.html",
                "Judge of the Circuit Court": "pregajcc.html"},
    "primary": {"President and Vice President of the United States": "prepapre.html",
                "Representative in Congress": "preparep.html",
                "Judge of the Circuit Court": "prepajcc.html"},
}


def html_totals(fn):
    import subprocess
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
    for office, page in OFFICE_PAGES[label].items():
        # the page holds one table per district/party, each ending in a Total row whose numbers
        # are the per-candidate totals; compare the multiset of per-candidate sums
        expected = sorted(x for t in html_totals(page) for x in t)
        our = collections.Counter()
        for c, o, d, p, n, v in data:
            if o == office:
                our[(d, p, n)] += v
        ours = sorted(our.values())
        if len(expected) != len(ours):
            print(f"   {label} {office}: page has {len(expected)} candidate totals, we have {len(ours)}")
            continue
        if sorted(expected) == ours:
            print(f"   {label} {office}: {len(ours)} candidate totals match the published page")
        else:
            diff = sorted(set(ours) - set(expected)), sorted(set(expected) - set(ours))
            print(f"   MISMATCH {label} {office}: totals differ; ours-only={diff[0][:3]} page-only={diff[1][:3]}")

print("\nwriting outputs...")
header = ["county", "office", "district", "party", "candidate", "votes",
          "early_voting", "mail", "provisional", "election_day"]

if not os.path.exists(OUT):
    os.makedirs(OUT)

key = lambda r: (county_order[r[0]], r[1], r[2], r[3], r[4])
for label, fname, rows in [("primary", "19960305__md__primary__county.csv", prim),
                           ("general", "19961105__md__general__county.csv", gen)]:
    with open(f"{OUT}/{fname}", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows((r[0], r[1], r[2], r[3], r[4], r[5], "", "", "", r[5])
                    for r in sorted(rows, key=key))
print("done")
