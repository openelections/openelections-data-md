r"""Convert official Maryland SBE 2002 election results to OpenElections format.

The 2002 archive publishes no election_data CSVs; it publishes county-level results as
space-padded, pipe-delimited dumps in

  https://elections.maryland.gov/elections/archive/2002/results/p_all_offices.txt   (primary)
  https://elections.maryland.gov/elections/archive/2002/results/g_all_offices.txt   (general)

Fields: Office Name | District ("-" if none) | County | Last Name | Middle Name | First Name |
Party | Winner (0/1, \\N for questions/judges) | Vote-For text | Votes | \\N. For the retention
judges ("Judge, Court of ...") col 9 holds "Yes/No" label text and col 10 the Against count; for
"Statewide Ballot Question" rows col 3 is "Question NN", col 9 the For votes and col 10 the
Against votes.

Outputs (OpenElections MD conventions):
  20020910__md__primary__county.csv   county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day
  20021105__md__general__county.csv   county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day

Notes:
  * These dumps are county totals with no canvass breakdown — early_voting/mail/provisional are
    blank and the vote counts go in the election_day column (the only votes column available).
  * The 2002 archive covers only state/federal/circuit/canvass results: governor, comptroller,
    attorney general, representative in congress, state senator, house of delegates, circuit
    court judges (primary per party), appellate-court retention judges and the three statewide
    ballot questions (general only). County-level local offices (sheriff, county council, board
    of education, clerk of court, register of wills, state's attorney, orphans court) were never
    published for 2002, and the per-county HTML result pages carry the same limited office list.
  * Candidate names are reconstructed as "First Middle Last" from the dump's Last/Middle/First
    fields (\N fields are dropped), e.g. "Robert L. Ehrlich" from "Ehrlich | L. | Robert".
  * Ballot questions become office "Ballot Question 01".."Ballot Question 03" (published as
    "Statewide Ballot Question") with Yes / No rows.
  * Retention judges get a "<judge>" Yes row (their For votes) and "<judge> - No" row (Against).
  * District "-" is kept blank; "01".."47" and House subdistricts ("01A".."38B") kept as-is.

Usage: python3 -I md_2002_results.py [src_dir] [out_dir]
"""

import os
import re
import sys
import collections

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/md2002dl"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/Users/dwillis/code/openelections-data-md/2002"

ws = re.compile(r"\s+")


def clean(s):
    return ws.sub(" ", s.strip())


def votes_int(s):
    s = clean(s)
    if not s or s == "\\N":
        return 0
    return int(float(s))


COUNTY_MAP = {
    "Allegany County": "Allegany", "Anne Arundel County": "Anne Arundel",
    "Baltimore City": "Baltimore City", "Baltimore County": "Baltimore County",
    "Calvert County": "Calvert", "Caroline County": "Caroline", "Carroll County": "Carroll",
    "Cecil County": "Cecil", "Charles County": "Charles", "Dorchester County": "Dorchester",
    "Frederick County": "Frederick", "Garrett County": "Garrett", "Harford County": "Harford",
    "Howard County": "Howard", "Kent County": "Kent", "Montgomery County": "Montgomery",
    "Prince George's County": "Prince George's", "Queen Anne's County": "Queen Anne's",
    "Somerset County": "Somerset", "St. Mary's County": "St. Mary's", "Talbot County": "Talbot",
    "Washington County": "Washington", "Wicomico County": "Wicomico",
    "Worcester County": "Worcester",
}

county_order = {name: i for i, name in enumerate(
    v for v in COUNTY_MAP.values())}


def parse_dump(fn):
    """Rows: (county, office, district, party, candidate, votes, extra_votes_or_None)."""
    out = []
    for line in open(f"{SRC}/{fn}", encoding="cp1252"):
        p = [clean(x) for x in line.rstrip("\r\n").split("|")]
        office, district, county_raw = p[0], p[1], p[2]
        county = COUNTY_MAP[county_raw]
        district = "" if district in ("-", "") else district
        if office == "Statewide Ballot Question":
            office = f"Ballot Question {p[3].replace('Question ', '')}"
            out.append((county, office, district, "", "Yes", votes_int(p[9])))
            out.append((county, office, district, "", "No", votes_int(p[10])))
        elif office.startswith("Judge, Court of"):
            # retention judge: p[9] = Yes votes, p[10] = No votes
            name = " ".join(x for x in (p[5], p[4], p[3]) if x != "\\N")
            out.append((county, office, district, "BOT", name, votes_int(p[9])))
            out.append((county, office, district, "BOT", f"{name} - No", votes_int(p[10])))
        else:
            if p[3].startswith("zz"):      # write-in code (zz998): "Other Write-Ins" candidates
                name = "Other Write-Ins"
            else:
                name = " ".join(x for x in (p[5], p[4], p[3]) if x != "\\N")
            out.append((county, office, district, p[6], name, votes_int(p[9])))
    return out


# sanity: no duplicate (county, office, district, party, name) keys

def check(rows, label):
    keys = collections.Counter((r[0], r[1], r[2], r[3], r[4]) for r in rows)
    dups = {k: v for k, v in keys.items() if v > 1}
    if dups:
        print(f"  WARNING {label}: {len(dups)} duplicate keys, e.g. {list(dups.items())[:3]}")
    else:
        print(f"  {label}: no duplicate keys")


print("parsing primary results...")
prim = parse_dump("p_all_offices.txt")
check(prim, "primary")
print("parsing general results...")
gen = parse_dump("g_all_offices.txt")
check(gen, "general")

print("\nwriting outputs...")
header = ["county", "office", "district", "party", "candidate", "votes",
          "early_voting", "mail", "provisional", "election_day"]

if not os.path.exists(OUT):
    os.makedirs(OUT)

with open(f"{OUT}/20020910__md__primary__county.csv", "w", newline="") as f:
    w = __import__("csv").writer(f)
    w.writerow(header)
    w.writerows((r[0], r[1], r[2], r[3], r[4], r[5], "", "", "", r[5])
                for r in sorted(prim, key=lambda r: (county_order[r[0]], r[1], r[2], r[3], r[4])))

with open(f"{OUT}/20021105__md__general__county.csv", "w", newline="") as f:
    w = __import__("csv").writer(f)
    w.writerow(header)
    w.writerows((r[0], r[1], r[2], r[3], r[4], r[5], "", "", "", r[5])
                for r in sorted(gen, key=lambda r: (county_order[r[0]], r[1], r[2], r[3], r[4])))
print("done")
