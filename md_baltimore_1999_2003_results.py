r"""Convert official Maryland SBE 1999 and 2003 Baltimore City election data CSVs to OpenElections format.

Source files (https://elections.maryland.gov/elections/archive/baltimore/election_data/):
  1999  Baltimore_City_By_Precinct_{Democratic,Republican}_Primary_1999.csv, ..._By_Precinct_General_1999.csv
        baltimore_city_democratic_primary_1999.csv (lowercase!), Baltimore_City_Republican_Primary_1999.csv,
        Baltimore_City_General_1999.csv, Baltimore_City_Questions_General_1999.csv / _By_Precinct_General_1999.csv
  2003  Baltimore_City_By_Precinct_{Democratic,Republican}_Primary_2003.csv, ..._By_Precinct_General_2003.csv
        Baltimore_City_{Democratic,Republican}_Primary_2003.csv, Baltimore_City_General_2003.csv,
        Baltimore_City_Questions_General_2003.csv / _By_Precinct_General_2003.csv

Outputs (OpenElections convention for a locality election):
  19990914__md__baltimore_city__primary__precinct.csv   county,precinct,office,district,candidate,party,votes
  19991102__md__baltimore_city__general__precinct.csv   county,precinct,office,district,candidate,party,votes
  19990914__md__baltimore_city__primary__county.csv     county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day
  19991102__md__baltimore_city__general__county.csv     county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day
  and the same four files for 2003 (20030909 primary / 20031104 general).

Notes:
  * Every row is Baltimore City; the precinct CSVs are unquoted and use "Candidate" while the
    county CSVs use "Candidate Name" (same convention as 2007; unlike 2007, the two levels use
    identical candidate spellings, so validation joins on the full name).
  * There is no early voting in these files: the 1999 canvass is election night + absentees only
    (no 2nd-absentee or provisional columns); the 2003 canvass is election night + absentees +
    2nd absentees, and the general adds provisional. Missing columns leave the output cell blank.
    "mail" merges the first and (where present) second absentee canvasses.
  * Ballot questions: 12 citywide questions ("A".."L") in 1999, 17 ("A".."Q") in 2003, appended
    as office "Ballot Question A" with Yes / No rows at both levels.
  * The precinct files carry only "Election Night Votes", so precinct rows are election-day
    votes only and won't sum to the county totals.

Usage: python3 -I md_baltimore_1999_2003_results.py [src_dir] [out_dir]
"""

import csv
import os
import re
import sys
import collections

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/bc9903dl"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/Users/dwillis/code/openelections-data-md"

COUNTY_NAME = "Baltimore City"

YEARS = [
    {"year": "1999", "prim_date": "19990914", "gen_date": "19991102"},
    {"year": "2003", "prim_date": "20030909", "gen_date": "20031104"},
]

ws = re.compile(r"\s{2,}")


def clean(s):
    return ws.sub(" ", s).strip()


def votes_int(s):
    s = clean(s or "")
    if not s or s.upper() == "#NULL#":
        return 0
    return int(float(s))


def read_csv(fn):
    with open(f"{SRC}/{fn}", encoding="cp1252") as f:
        return list(csv.DictReader(f))


def precinct_rows(fn):
    """Candidate rows (or, if the file is a questions file, Yes/No rows)."""
    rows = []
    for r in read_csv(fn):
        if "Candidate" in r:      # candidate file: "Candidate" (precinct) / "Candidate Name" (county)
            rows.append({
                "precinct": f"{clean(r['Election District'])}-{clean(r['Election Precinct'])}",
                "office": clean(r["Office Name"]),
                "district": clean(r["Office District"]),
                "candidate": clean(r["Candidate"]),
                "party": clean(r["Party"]),
                "votes": votes_int(r["Election Night Votes"]),
            })
        else:                     # questions file (precinct)
            office = f"Ballot Question {clean(r['Question Number'])}"
            precinct = f"{clean(r['Election District'])}-{clean(r['Election Precinct'])}"
            yes = votes_int(r["Election Night Votes"])
            no = votes_int(r["Election Night Votes Against"])
            if yes or no:
                rows.append({"precinct": precinct, "office": office, "district": "",
                             "candidate": "Yes", "party": "", "votes": yes})
            if no:
                rows.append({"precinct": precinct, "office": office, "district": "",
                             "candidate": "No", "party": "", "votes": no})
    return rows


def county_rows(fn, name_col):
    def breakdown(against=False):
        suffix = " Against" if against else ""

        def val(column):
            return votes_int(r.get(f"{column}{suffix}")) if f"{column}{suffix}" in r else ""

        mail = val("Absentees Votes")
        second = val("2nd Absentees Votes")
        mail = mail + second if second != "" else mail
        return {"votes": val("Total Votes"), "early_voting": "",
                "election_day": val("Election Night Votes"),
                "provisional": val("Provisional Votes"),
                "mail": mail}

    rows = []
    for r in read_csv(fn):
        rows.append({
            "office": clean(r["Office Name"]),
            "district": clean(r["Office District"]),
            "party": clean(r["Party"]),
            "candidate": clean(r[name_col]),
            "breakdown": breakdown(),
        })
    return rows


def question_county_rows(fn):
    out = []
    for r in read_csv(fn):
        office = f"Ballot Question {clean(r['Question Number'])}"

        def val(column):
            return votes_int(r.get(column)) if column in r else ""

        second = val("2nd Absentees Votes")
        mail = val("Absentees Votes") + second if second != "" else val("Absentees Votes")
        second_a = val("2nd Absentees Votes Against")
        mail_a = (val("Absentees Votes Against") + second_a
                  if second_a != "" else val("Absentees Votes Against"))
        for cand in ("Yes", "No"):
            suffix = " Against" if cand == "No" else ""
            breakdown = {
                "votes": val(f"Total Votes{suffix}"),
                "early_voting": "",
                "mail": mail if cand == "Yes" else mail_a,
                "provisional": val(f"Provisional Votes{suffix}"),
                "election_day": val(f"Election Night Votes{suffix}"),
            }
            if cand == "No" and not any(breakdown.values()):
                continue
            if cand == "Yes" or any(breakdown.values()):
                out.append({"office": office, "district": "", "party": "",
                            "candidate": cand, "breakdown": breakdown})
    return out


precinct_header = ["county", "precinct", "office", "district", "candidate", "party", "votes"]
county_header = ["county", "office", "district", "party", "candidate", "votes",
                 "early_voting", "mail", "provisional", "election_day"]


def precinct_output_rows(rows):
    return [[COUNTY_NAME, r["precinct"], r["office"], r["district"], r["candidate"],
             r["party"], r["votes"]] for r in rows]


for spec in YEARS:
    year = spec["year"]
    year_dir = f"{OUT}/{year}"
    os.makedirs(year_dir, exist_ok=True)
    print(f"\n=== {year}")

    prim_p = (precinct_rows(f"Baltimore_City_By_Precinct_Democratic_Primary_{year}.csv")
              + precinct_rows(f"Baltimore_City_By_Precinct_Republican_Primary_{year}.csv"))
    gen_p = precinct_rows(f"Baltimore_City_By_Precinct_General_{year}.csv")
    gen_p += precinct_rows(f"Baltimore_City_Questions_By_Precinct_General_{year}.csv")
    print(f"precinct rows: primary {len(prim_p)}, general {len(gen_p)}")

    county = {}
    for label, dest_date, files in [
        ("primary", spec["prim_date"],
         [f"baltimore_city_democratic_primary_{year}.csv" if year == "1999"
          else f"Baltimore_City_Democratic_Primary_{year}.csv",
          f"Baltimore_City_Republican_Primary_{year}.csv"]),
        ("general", spec["gen_date"], [f"Baltimore_City_General_{year}.csv"]),
    ]:
        rows = []
        for fn in files:
            rows += county_rows(fn, "Candidate Name")
        if label == "general":
            rows += question_county_rows(f"Baltimore_City_Questions_General_{year}.csv")
        county[dest_date] = rows
        with open(f"{year_dir}/{dest_date}__md__baltimore_city__{label}__county.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(county_header)
            w.writerows([[COUNTY_NAME, r["office"], r["district"], r["party"], r["candidate"], *r["breakdown"].values()]
                         for r in rows])

    for label, dest_date, rows in [("primary", spec["prim_date"], prim_p),
                                   ("general", spec["gen_date"], gen_p)]:
        with open(f"{year_dir}/{dest_date}__md__baltimore_city__{label}__precinct.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(precinct_header)
            w.writerows(precinct_output_rows(rows))

    # validation: precinct election-night sums vs county election-day column
    for label, dest_date, rows in [("primary", spec["prim_date"], prim_p),
                                   ("general", spec["gen_date"], gen_p)]:
        p = collections.Counter()
        for r in rows:
            if r["office"].startswith("Ballot Question"):
                continue
            p[(r["office"], r["district"], r["candidate"], r["party"])] += r["votes"]
        bad = 0
        for r in county[dest_date]:
            if r["office"].startswith("Ballot Question"):
                continue      # questions are validated separately below
            key = (r["office"], r["district"], r["candidate"], r["party"])
            expect = r["breakdown"]["election_day"]
            if p.get(key) != expect:
                bad += 1
                if bad <= 10:
                    print(f"   MISMATCH [{label}]: {key}: precincts={p.get(key)} county={expect}")
        print(f"   {label} candidate-column mismatches: {bad}")

    # validation 2: questions
    q = collections.Counter()
    for r in gen_p:
        if r["office"].startswith("Ballot Question"):
            q[(r["office"], r["candidate"])] += r["votes"]
    bad = 0
    for r in read_csv(f"Baltimore_City_Questions_General_{year}.csv"):
        office = f"Ballot Question {clean(r['Question Number'])}"
        for cand, expect in (("Yes", votes_int(r["Election Night Votes"])),
                             ("No", votes_int(r["Election Night Votes Against"]))):
            if (q.get((office, cand)) or 0) != expect:
                bad += 1
                if bad <= 10:
                    print(f"   MISMATCH [questions]: {office} {cand}: precincts={q.get((office, cand))} county={expect}")
    print(f"   question EN mismatches: {bad}")
