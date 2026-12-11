"""Convert official Maryland SBE 2011 Baltimore City election data CSVs to OpenElections format.

Source files (https://elections.maryland.gov/elections/archive/baltimore/election_data/):
  - Baltimore_City_By_Precinct_{Democratic,Republican}_2011_Primary.csv
  - Baltimore_City_By_Precinct_2011_General.csv
  - Baltimore_City_County_{Democratic,Republican}_2011_Primary.csv
  - Baltimore_City_County_2011_General.csv
  (The *_local_legislative_districts_* / *_state_legislative_districts_* files restate the same
  races by councilmanic district and are not used.)

Outputs (OpenElections convention for a locality election, e.g. 20130910__ny__nyc__primary__precinct.csv):
  20110913__md__baltimore_city__primary__precinct.csv  county,precinct,office,district,candidate,party,votes
  20111108__md__baltimore_city__general__precinct.csv  county,precinct,office,district,candidate,party,votes
  20110913__md__baltimore_city__primary__county.csv    county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day
  20111108__md__baltimore_city__general__county.csv    county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day

Notes:
  * Every county row is Baltimore City ("03" in the source). Ballot questions: there were none
    in 2011, and no question files are published.
  * The county files cover the full canvass — election night, absentees (1st + 2nd canvass,
    merged into "mail"), provisional — but have no Early Votes column (Baltimore City municipal
    elections had no early voting in 2011), so early_voting is left blank.
  * The "votes" column is Total Votes; election_day is the Election Night Votes column.
  * No Against votes: unlike judicial retention races, nothing in these elections is voted
    for/against, and the Against columns are blank throughout.
  * The precinct files carry only "Election Night Votes", so precinct rows are election-day
    votes only and won't sum to the county totals.
  * The county files include per-candidate write-in rows; write-in rows report their canvass
    components as literal "0" rather than blank, so blank/zero breakdown cells stay 0 for rows
    the candidate does have (a zero is a published value here, not a suppression).

Usage: python3 -I md_baltimore_2011_results.py [src_dir] [out_dir]
"""

import csv
import os
import re
import sys
import collections

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/bc2011dl"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/Users/dwillis/code/openelections-data-md/2011"

COUNTY_NAME = "Baltimore City"

ws = re.compile(r"\s{2,}")


def clean(s):
    return ws.sub(" ", s).strip()


def votes_int(s):
    s = clean(s)
    if not s or s.upper() == "#NULL#":
        return 0
    return int(float(s))


def read_csv(fn):
    with open(f"{SRC}/{fn}", encoding="cp1252") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- precinct files

def parse_precinct_files(files):
    rows = []
    for fn in files:
        for r in read_csv(fn):
            against_col = "Election Night Votes Against"
            rows.append({
                "precinct": f"{clean(r['Election District'])}-{clean(r['Election Precinct'])}",
                "office": clean(r["Office Name"]),
                "district": clean(r.get("Office District", "")),
                "candidate": clean(r["Candidate Name"]),
                "party": clean(r.get("Party", "")),
                "votes": votes_int(r["Election Night Votes"]),
            })
    return rows


PRIMARY_PRECINCT_FILES = [
    "Baltimore_City_By_Precinct_Democratic_2011_Primary.csv",
    "Baltimore_City_By_Precinct_Republican_2011_Primary.csv",
]

prim_rows = parse_precinct_files(PRIMARY_PRECINCT_FILES)
gen_rows = parse_precinct_files(["Baltimore_City_By_Precinct_2011_General.csv"])
print(f"primary: {len(prim_rows)} rows, general: {len(gen_rows)} rows")

# ---------------------------------------------------------------- county files


def parse_county_file(fn):
    """Per-candidate rows from a City_County_*.csv. The 2011 files have no Early Votes column."""
    def breakdown(against=False):
        suffix = " Against" if against else ""
        vals = {
            "election_day": votes_int(r[f"Election Night Votes{suffix}"]),
            "mail": votes_int(r[f"Absentees Votes{suffix}"]) + votes_int(r[f"2nd Absentees Votes{suffix}"]),
            "provisional": votes_int(r[f"Provisional Votes{suffix}"]),
        }
        return {"votes": votes_int(r[f"Total Votes{suffix}"]),
                "early_voting": "", **vals}

    rows = []
    for r in read_csv(fn):
        rows.append({
            "office": clean(r["Office Name"]),
            "district": clean(r["Office District"]),
            "party": clean(r["Party"]),
            "candidate": clean(r["Candidate Name"]),
            "breakdown": breakdown(),
        })
    return rows


primary_county, general_county = [], []
for suffix, dest in [("Democratic_2011_Primary", primary_county),
                     ("Republican_2011_Primary", primary_county),
                     ("2011_General", general_county)]:
    for r in parse_county_file(f"Baltimore_City_County_{suffix}.csv"):
        dest.append([COUNTY_NAME, r["office"], r["district"], r["party"], r["candidate"], *r["breakdown"].values()])

# ---------------------------------------------------------------- write outputs

def precinct_output_rows(rows):
    return [[COUNTY_NAME, r["precinct"], r["office"], r["district"], r["candidate"],
             r["party"], r["votes"]] for r in rows]


print("\nwriting outputs...")
precinct_header = ["county", "precinct", "office", "district", "candidate", "party", "votes"]
county_header = ["county", "office", "district", "party", "candidate", "votes",
                 "early_voting", "mail", "provisional", "election_day"]

if not os.path.exists(OUT):
    os.makedirs(OUT)

with open(f"{OUT}/20110913__md__baltimore_city__primary__precinct.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(precinct_header)
    w.writerows(precinct_output_rows(prim_rows))

with open(f"{OUT}/20111108__md__baltimore_city__general__precinct.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(precinct_header)
    w.writerows(precinct_output_rows(gen_rows))

with open(f"{OUT}/20110913__md__baltimore_city__primary__county.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(county_header)
    w.writerows(primary_county)

with open(f"{OUT}/20111108__md__baltimore_city__general__county.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(county_header)
    w.writerows(general_county)
print("done")

# ---------------------------------------------------------------- validation

# Compare precinct election-night sums against the county files' election-day column.


def compare(label, rows, county_rows):
    p = collections.Counter()
    for r in rows:
        p[(r["office"], r["district"], r["candidate"], r["party"])] += r["votes"]
    bad = 0
    for r in county_rows:
        key = (r["office"], r["district"], r["candidate"], r["party"])
        expect = r["breakdown"]["election_day"]
        got = p.get(key)
        if got != expect:
            bad += 1
            if bad <= 15:
                print(f"   MISMATCH [{label}]: {key}: precincts={got} county={expect}")
    print(f"   {label} mismatches: {bad}")


print("\n-- validation 1: precinct election-night sums vs county file rows (general)")
compare("general", gen_rows, parse_county_file("Baltimore_City_County_2011_General.csv"))

print("\n-- validation 2: primary precinct sums vs county file rows")
prim_county = (parse_county_file("Baltimore_City_County_Democratic_2011_Primary.csv")
               + parse_county_file("Baltimore_City_County_Republican_2011_Primary.csv"))
compare("primary", prim_rows, prim_county)
