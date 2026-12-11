"""Convert official Maryland SBE 2007 Baltimore City election data CSVs to OpenElections format.

Source files (https://elections.maryland.gov/elections/archive/baltimore/election_data/):
  - Baltimore_City_By_Precinct_{Democratic,Republican}_Primary_2007.csv
  - Baltimore_City_By_Precinct_General_2007.csv
  - Baltimore_City_{Democratic,Republican}_Primary_2007.csv
  - Baltimore_City_General_2007.csv
  - Baltimore_City_Questions_By_Precinct_General_2007.csv / Baltimore_City_Questions_General_2007.csv

Outputs (OpenElections convention for a locality election):
  20070911__md__baltimore_city__primary__precinct.csv  county,precinct,office,district,candidate,party,votes
  20071106__md__baltimore_city__general__precinct.csv  county,precinct,office,district,candidate,party,votes
  20070911__md__baltimore_city__primary__county.csv    county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day
  20071106__md__baltimore_city__general__county.csv    county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day

Notes:
  * Every row is Baltimore City; these CSVs are unquoted and use slightly different column names
    than the statewide files ("Candidate" instead of "Candidate Name", no County column).
  * The county files cover the full canvass — election night, absentees (1st + 2nd canvass,
    merged into "mail"), provisional — but have no Early Votes column (Baltimore City municipal
    elections had no early voting), so early_voting is left blank.
  * Ballot question: one citywide question ("A") in the general, appended as office
    "Ballot Question A" with Yes / No rows.
  * The precinct files carry only "Election Night Votes", so precinct rows are election-day
    votes only and won't sum to the county totals.
  * The precinct files spell candidate names last-name-first, with lighter punctuation and
    abbreviated first/middle names than the county files ("Rawlings-Blake, S." vs "Stephanie
    Rawlings-Blake"); each file's own spelling is kept in the outputs, so the two levels join
    on last name within an office group rather than on the full name string.

Usage: python3 -I md_baltimore_2007_results.py [src_dir] [out_dir]
"""

import csv
import os
import re
import sys
import collections

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/bc2007dl"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/Users/dwillis/code/openelections-data-md/2007"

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
            rows.append({
                "precinct": f"{clean(r['Election District'])}-{clean(r['Election Precinct'])}",
                "office": clean(r["Office Name"]),
                "district": clean(r.get("Office District", "")),
                "candidate": clean(r.get("Candidate Name") or r.get("Candidate")),
                "party": clean(r.get("Party", "")),
                "votes": votes_int(r["Election Night Votes"]),
            })
    return rows


PRIMARY_PRECINCT_FILES = [
    "Baltimore_City_By_Precinct_Democratic_Primary_2007.csv",
    "Baltimore_City_By_Precinct_Republican_Primary_2007.csv",
]

prim_rows = parse_precinct_files(PRIMARY_PRECINCT_FILES)
gen_rows = parse_precinct_files(["Baltimore_City_By_Precinct_General_2007.csv"])
print(f"primary: {len(prim_rows)} rows, general: {len(gen_rows)} rows")

# Ballot question at precinct level (general election only).
for r in read_csv("Baltimore_City_Questions_By_Precinct_General_2007.csv"):
    office = f"Ballot Question {clean(r['Question Number'])}"
    precinct = f"{clean(r['Election District'])}-{clean(r['Election Precinct'])}"
    yes = votes_int(r["Election Night Votes"])
    no = votes_int(r["Election Night Votes Against"])
    if yes or no:
        gen_rows.append({"precinct": precinct, "office": office, "district": "",
                         "candidate": "Yes", "party": "", "votes": yes})
    if no:
        gen_rows.append({"precinct": precinct, "office": office, "district": "",
                         "candidate": "No", "party": "", "votes": no})

# ---------------------------------------------------------------- county files


def parse_county_file(fn):
    """Per-candidate rows from a City_*_2007.csv. The 2007 files have no Early Votes column."""
    def breakdown(against=False):
        suffix = " Against" if against else ""
        return {"votes": votes_int(r[f"Total Votes{suffix}"]),
                "early_voting": "",
                "election_day": votes_int(r[f"Election Night Votes{suffix}"]),
                "mail": votes_int(r[f"Absentees Votes{suffix}"]) + votes_int(r[f"2nd Absentees Votes{suffix}"]),
                "provisional": votes_int(r[f"Provisional Votes{suffix}"])}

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


def question_county_rows(fn):
    """The citywide question's full canvass; there is no per-county tag, the file is citywide."""
    vals = list(csv.DictReader(open(f"{SRC}/{fn}", encoding="cp1252")))
    out = []
    for r in vals:
        office = f"Ballot Question {clean(r['Question Number'])}"
        yes = [votes_int(r["Total Votes"]), "",
               votes_int(r["Absentees Votes"]) + votes_int(r["2nd Absentees Votes"]),
               votes_int(r["Provisional Votes"]), votes_int(r["Election Night Votes"])]
        no = [votes_int(r["Total Votes Against"]), "",
              votes_int(r["Absentees Votes Against"]) + votes_int(r["2nd Absentees Votes Against"]),
              votes_int(r["Provisional Votes Against"]), votes_int(r["Election Night Votes Against"])]
        out.append([COUNTY_NAME, office, "", "", "Yes", *yes])
        if any(no):
            out.append([COUNTY_NAME, office, "", "", "No", *no])
    return out


primary_county, general_county = [], []
for suffix, dest in [("Democratic_Primary_2007", primary_county),
                     ("Republican_Primary_2007", primary_county),
                     ("General_2007", general_county)]:
    for r in parse_county_file(f"Baltimore_City_{suffix}.csv"):
        dest.append([COUNTY_NAME, r["office"], r["district"], r["party"], r["candidate"], *r["breakdown"].values()])

general_county.extend(question_county_rows("Baltimore_City_Questions_General_2007.csv"))

# ---------------------------------------------------------------- write outputs

print("\nwriting outputs...")
precinct_header = ["county", "precinct", "office", "district", "candidate", "party", "votes"]
county_header = ["county", "office", "district", "party", "candidate", "votes",
                 "early_voting", "mail", "provisional", "election_day"]


def precinct_output_rows(rows):
    return [[COUNTY_NAME, r["precinct"], r["office"], r["district"], r["candidate"],
             r["party"], r["votes"]] for r in rows]


if not os.path.exists(OUT):
    os.makedirs(OUT)

with open(f"{OUT}/20070911__md__baltimore_city__primary__precinct.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(precinct_header)
    w.writerows(precinct_output_rows(prim_rows))

with open(f"{OUT}/20071106__md__baltimore_city__general__precinct.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(precinct_header)
    w.writerows(precinct_output_rows(gen_rows))

with open(f"{OUT}/20070911__md__baltimore_city__primary__county.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(county_header)
    w.writerows(primary_county)

with open(f"{OUT}/20071106__md__baltimore_city__general__county.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(county_header)
    w.writerows(general_county)
print("done")

# ---------------------------------------------------------------- validation

# Compare precinct election-night sums against the county files' election-day column. The
# precinct files spell candidate names last-name-first with lighter punctuation, and abbreviate
# first/middle names ("Rawlings-Blake, S." vs "Stephanie Rawlings-Blake"; "Spector, R. Rikki" vs
# "Rochelle Rikki Spector"), so candidates pair on the last name token within an office group,
# plus the group total is compared; each file's own spelling is kept in the outputs.

def lastname(name):
    return name.split(",")[0].split()[-1].strip().lower()


prim_county = (parse_county_file("Baltimore_City_Democratic_Primary_2007.csv")
               + parse_county_file("Baltimore_City_Republican_Primary_2007.csv"))
for label, rows, county_rows in (("general", gen_rows, parse_county_file("Baltimore_City_General_2007.csv")),
                                 ("primary", prim_rows, prim_county)):
    p = collections.defaultdict(collections.Counter)
    for r in rows:
        p[(r["office"], r["district"], r["party"])][lastname(r["candidate"])] += r["votes"]
    bad = 0
    for r in county_rows:
        group = (r["office"], r["district"], r["party"])
        expect = r["breakdown"]["election_day"]
        got = p[group].get(lastname(r["candidate"]))
        if got != expect:
            bad += 1
            if bad <= 15:
                print(f"   MISMATCH [{label}]: {r['candidate']} ({group}): precincts={got} county={expect}")
    print(f"   {label} mismatches: {bad}")

print("\n-- validation 2: ballot question, precinct sums vs county file (election night)")
qr = list(csv.DictReader(open(f"{SRC}/Baltimore_City_Questions_General_2007.csv", encoding="cp1252")))[0]
office = f"Ballot Question {clean(qr['Question Number'])}"
q = collections.Counter()
for r in gen_rows:
    if r["office"] == office:
        q[r["candidate"]] += r["votes"]
for cand, expect in (("Yes", votes_int(qr["Election Night Votes"])),
                     ("No", votes_int(qr["Election Night Votes Against"]))):
    if q.get(cand) != expect:
        print(f"   MISMATCH: {office} {cand}: precincts={q.get(cand)} county={expect}")
print("   question EN mismatches:", sum(1 for cand, expect in
      (("Yes", votes_int(qr["Election Night Votes"])), ("No", votes_int(qr["Election Night Votes Against"])))
      if q.get(cand) != expect))
