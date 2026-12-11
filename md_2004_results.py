"""Convert official Maryland SBE 2004 election data CSVs to OpenElections format.

Source files (https://elections.maryland.gov/elections/archive/2004/election_data/):
  - Per-county *_By_Precinct_General_2004.csv (no statewide All_By_Precinct file in 2004)
  - Per-county *_By_Precinct_{Democratic,Republican,NonPartisan}_Primary_2004.csv
  - Per-county *_General_2004.csv and *_{Democratic,Republican,NonPartisan}_Primary_2004.csv
  - {C}_Questions_General_2004.csv / {C}_Questions_By_Precinct_General_2004.csv for the 12
    counties with question files (there were no statewide questions in 2004;
    St. Mary's files use the "Saint_Marys" spelling)

Outputs (OpenElections MD conventions):
  20040302__md__primary__precinct.csv   county,precinct,office,district,candidate,party,votes
  20041102__md__general__precinct.csv   county,precinct,office,district,candidate,party,votes
  20040302__md__primary__county.csv     county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day
  20041102__md__general__county.csv     county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day

Notes:
  * Precinct data carries only "Election Night Votes", so precinct rows are election-day votes
    only and won't sum to county totals.
  * County files report the full canvass: election night, absentees (1st + "Second" canvass,
    merged into "mail"), provisional; "votes" = Total Votes. No Early Votes columns (early
    voting in Maryland began in 2010), so early_voting is left blank.
  * 2004 files differ from 2006+ in several ways: vote counts carry ".00" decimals, column
    names are "Candidate" (not "Candidate Name") and "Second Absentees Votes" (not "2nd
    Absentees Votes"), ballot questions use a "Question" column (values "A", "B", ...), and
    unlike later cycles the county files carry a "County" column (the office name is spelled
    out longer, e.g. "President and Vice President of the United States"). All office,
    candidate, and office-name strings are kept as published.
  * Judicial retention races (Yes/Against columns in the general) are split into "<judge>" and
    "<judge> - No" rows.
  * Ballot questions (general only; local ones only) are appended as office "Ballot Question N"
    rows with candidates Yes / No.
  * The general precinct files reuse the "Other Write-Ins" once per contest district within a
    precinct, which the dedupe rule keeps as genuine contest instances.
  * Unlike 2006, every county file uses two-digit county codes and fully padded numeric office
    districts — no district normalization is needed.

Usage: python3 -I md_2004_results.py [src_dir] [out_dir]
"""

import csv
import os
import re
import sys
import collections

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/md2004dl"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/Users/dwillis/code/openelections-data-md/2004"

# SBE county codes, alphabetical (Baltimore City = 03, Baltimore County = 04).
COUNTY_NAMES = {
    "01": "Allegany", "02": "Anne Arundel", "03": "Baltimore City", "04": "Baltimore County",
    "05": "Calvert", "06": "Caroline", "07": "Carroll", "08": "Cecil", "09": "Charles",
    "10": "Dorchester", "11": "Frederick", "12": "Garrett", "13": "Harford", "14": "Howard",
    "15": "Kent", "16": "Montgomery", "17": "Prince George's", "18": "Queen Anne's",
    "19": "St. Mary's", "20": "Somerset", "21": "Talbot", "22": "Washington", "23": "Wicomico",
    "24": "Worcester",
}

COUNTIES = [
    "Allegany", "Anne_Arundel", "Baltimore", "Baltimore_City", "Calvert", "Caroline",
    "Carroll", "Cecil", "Charles", "Dorchester", "Frederick", "Garrett", "Harford", "Howard",
    "Kent", "Montgomery", "Prince_Georges", "Queen_Annes", "Saint_Marys", "Somerset", "Talbot",
    "Washington", "Wicomico", "Worcester",
]

ws = re.compile(r"\s{2,}")


def clean(s):
    return ws.sub(" ", s).strip()


def votes_int(s):
    s = clean(s or "")
    if not s or s.upper() == "#NULL#":     # 2004 votes carry ".00" decimals; zero is ".00"
        return 0
    return int(float(s))


def read_csv(fn):
    with open(f"{SRC}/{fn}", encoding="cp1252") as f:
        return [dict((k, v) for k, v in r.items() if k is not None)  # some rows have a trailing empty field
                for r in csv.DictReader(f)]


def question_office(number):
    return f"Ballot Question {clean(number)}"


# ---------------------------------------------------------------- precinct files

def parse_precinct_file(fn):
    rows = []
    for r in read_csv(fn):
        against_col = "Election Night Votes Against"
        rows.append({
            "county": COUNTY_NAMES[clean(r["County"]).zfill(2)],
            "precinct": f"{clean(r['Election District'])}-{clean(r['Election Precinct'])}",
            "office": clean(r["Office Name"]),
            "district": clean(r["Office District"]),
            "candidate": clean(r["Candidate"]),
            "party": clean(r.get("Party", "")),
            "cong": "",
            "votes": votes_int(r["Election Night Votes"]),
            "against": votes_int(r[against_col]) if clean(r.get(against_col) or "") else None,
        })
    return rows


def dedupe(rows):
    """Collapse the one duplicate pattern that exists in these files: a candidate reported twice in
    a precinct, once with a blank Office District and once with the contest's district, carrying
    identical votes. (The 2004 general precinct files have 302 multi-row groups, all 'Other
    Write-Ins' reported once per contest district, which this rule keeps.)"""
    by_key = collections.defaultdict(list)
    for r in rows:
        by_key[(r["county"], r["precinct"], r["office"], r["candidate"], r["party"])].append(r)
    out, dropped, skipped = [], 0, []
    for key, group in by_key.items():
        if len(group) == 1:
            out.append(group[0])
            continue
        dists = {r["district"] for r in group}
        votes = {r["votes"] for r in group}
        if len(group) == 2 and len(votes) == 1 and "" in dists and dists - {""} <= {r["cong"] for r in group}:
            out.append(next(r for r in group if r["district"] == ""))
            dropped += 1
            continue
        if len({(r["district"], r["votes"]) for r in group}) == len(group):
            out.extend(group)
            continue
        skipped.append(key)
        out.extend(group)
    if skipped:
        print(f"  WARNING: {len(skipped)} groups left as-is (unclassifiable duplicates), e.g.:")
        for k in skipped[:5]:
            print(f"    {k}")
    print(f"  dedupe: dropped {dropped} duplicate rows")
    return out


PRIMARY_PRECINCT_FILES = []
for c in COUNTIES:
    PRIMARY_PRECINCT_FILES.append(f"{c}_By_Precinct_Democratic_Primary_2004.csv")
    PRIMARY_PRECINCT_FILES.append(f"{c}_By_Precinct_Republican_Primary_2004.csv")
    fn = f"{c}_By_Precinct_NonPartisan_Primary_2004.csv"
    if os.path.exists(f"{SRC}/{fn}"):
        PRIMARY_PRECINCT_FILES.append(fn)   # only counties with a board-of-education primary have this file

print("parsing primary precinct files...")
prim_rows = dedupe(sum((parse_precinct_file(fn) for fn in PRIMARY_PRECINCT_FILES), []))
print(f"primary: {len(prim_rows)} unique rows")

print("parsing general precinct files...")
gen_rows = dedupe(sum((parse_precinct_file(f"{c}_By_Precinct_General_2004.csv") for c in COUNTIES), []))
print(f"general: {len(gen_rows)} unique rows")

# Ballot questions at precinct level (general election only). Question files exist for the 12
# counties that had local questions in 2004.
for c in COUNTIES:
    fn = f"{c}_Questions_By_Precinct_General_2004.csv"
    if not os.path.exists(f"{SRC}/{fn}"):
        continue
    for r in read_csv(fn):
        county = COUNTY_NAMES[clean(r["County"]).zfill(2)]
        office = question_office(r["Question"])
        precinct = f"{clean(r['Election District'])}-{clean(r['Election Precinct'])}"
        yes = votes_int(r["Election Night Votes"])
        no = votes_int(r["Election Night Votes Against"])
        if yes or no:
            gen_rows.append({"county": county, "precinct": precinct, "office": office, "district": "",
                             "candidate": "Yes", "party": "", "votes": yes, "against": None})
        if no:
            gen_rows.append({"county": county, "precinct": precinct, "office": office, "district": "",
                             "candidate": "No", "party": "", "votes": no, "against": None})

# ---------------------------------------------------------------- county files

PRIMARY_COUNTY_SUFFIXES = ["Democratic_Primary_2004", "Republican_Primary_2004",
                           "NonPartisan_Primary_2004"]


def parse_county_file(fn):
    """Per-candidate rows from a *_County-style 2004 csv (the files carry a County code column).
    Retention judges (and other for/against rows) get an extra '<name> - No' row. 2004 names the
    canvass columns "Second Absentees Votes" instead of "2nd Absentees Votes"."""
    def breakdown(against=False):
        suffix = " Against" if against else ""
        vals = {
            "early_voting": "",
            "election_day": votes_int(r[f"Election Night Votes{suffix}"]),
            "mail": votes_int(r[f"Absentees Votes{suffix}"]) + votes_int(r[f"Second Absentees Votes{suffix}"]),
            "provisional": votes_int(r[f"Provisional Votes{suffix}"]),
        }
        if any(k != "early_voting" and v < 0 for k, v in vals.items()):
            return {"votes": votes_int(r[f"Total Votes{suffix}"]),
                    "early_voting": "", "election_day": "", "mail": "", "provisional": ""}
        return {"votes": votes_int(r[f"Total Votes{suffix}"]), **vals}

    rows = []
    for r in read_csv(fn):
        base = {
            "county": COUNTY_NAMES[clean(r["County"]).zfill(2)],
            "office": clean(r["Office Name"]),
            "district": clean(r["Office District"]),
            "party": clean(r["Party"]),
            "candidate": clean(r["Candidate"]),
        }
        # only treat a row as for/against (judge retention) when some Against cell is nonzero
        if any(clean(r[k]) not in ("", "0", ".00", "0.00") for k in r if k.endswith("Against")):
            rows.append({**base, "candidate": f"{base['candidate']} - No",
                         "breakdown": breakdown(True)})
        rows.append({**base, "breakdown": breakdown()})
    return rows


primary_county, general_county = [], []
for c in COUNTIES:
    for suffix in PRIMARY_COUNTY_SUFFIXES:
        fn = f"{c}_{suffix}.csv"
        if suffix.startswith("NonPartisan") and not os.path.exists(f"{SRC}/{fn}"):
            continue      # only counties with a board-of-education (or local nonpartisan) primary have this file
        for r in parse_county_file(fn):
            primary_county.append([r["county"], r["office"], r["district"], r["party"], r["candidate"], *r["breakdown"].values()])
    for r in parse_county_file(f"{c}_General_2004.csv"):
        general_county.append([r["county"], r["office"], r["district"], r["party"], r["candidate"], *r["breakdown"].values()])

# Ballot questions at county level (general only; local questions only — there were no statewide
# questions in 2004, and every row in these files is tagged with the county's own code).
for c in COUNTIES:
    fn = f"{c}_Questions_General_2004.csv"
    if not os.path.exists(f"{SRC}/{fn}"):
        continue
    code = clean(COUNTIES[COUNTIES.index(c)])
    for r in read_csv(fn):
        county = COUNTY_NAMES[clean(r["County"]).zfill(2)]
        office = question_office(r["Question"])
        yes = [votes_int(r["Total Votes"]), "",
               votes_int(r["Absentees Votes"]) + votes_int(r["Second Absentees Votes"]),
               votes_int(r["Provisional Votes"]), votes_int(r["Election Night Votes"])]
        no = [votes_int(r["Total Votes Against"]), "",
              votes_int(r["Absentees Votes Against"]) + votes_int(r["Second Absentees Votes Against"]),
              votes_int(r["Provisional Votes Against"]), votes_int(r["Election Night Votes Against"])]
        general_county.append([county, office, "", "", "Yes", *yes])
        if any(no):
            general_county.append([county, office, "", "", "No", *no])

# ---------------------------------------------------------------- write outputs

print("\nwriting outputs...")
precinct_header = ["county", "precinct", "office", "district", "candidate", "party", "votes"]
county_header = ["county", "office", "district", "party", "candidate", "votes",
                 "early_voting", "mail", "provisional", "election_day"]

county_order = {name: i for i, name in enumerate(COUNTY_NAMES.values())}


def precinct_output_rows(rows):
    out = []
    for r in rows:
        out.append([r["county"], r["precinct"], r["office"], r["district"], r["candidate"],
                    r["party"], r["votes"]])
        if r["against"]:
            out.append([r["county"], r["precinct"], r["office"], r["district"],
                        f"{r['candidate']} - No", r["party"], r["against"]])
    return out


prim_out = sorted(precinct_output_rows(prim_rows),
                  key=lambda r: (county_order[r[0]], r[1], r[2], r[3], r[4]))
gen_out = sorted(precinct_output_rows(gen_rows),
                 key=lambda r: (county_order[r[0]], r[1], r[2], r[4]))

if not os.path.exists(OUT):
    os.makedirs(OUT)

with open(f"{OUT}/20040302__md__primary__precinct.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(precinct_header)
    w.writerows(prim_out)

with open(f"{OUT}/20041102__md__general__precinct.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(precinct_header)
    w.writerows(gen_out)

with open(f"{OUT}/20040302__md__primary__county.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(county_header)
    w.writerows(primary_county)

with open(f"{OUT}/20041102__md__general__county.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(county_header)
    w.writerows(general_county)
print("done")

# ---------------------------------------------------------------- validation

# Compare precinct election-night sums against the county files' election-day column, keyed on
# office + district + candidate + party (judges are listed per appellate district, "Other
# Write-Ins" per congressional/BOE district).


def compare(label, rows, county_rows):
    p = collections.Counter()
    for r in rows:
        p[(r["county"], r["office"], r["district"], r["candidate"], r["party"])] += r["votes"]
        if r["against"]:
            p[(r["county"], r["office"], r["district"], f"{r['candidate']} - No", r["party"])] += r["against"]
    bad = 0
    suppressed = []
    for r in county_rows:
        key = (r["county"], r["office"], r["district"], r["candidate"], r["party"])
        expect = r["breakdown"]["election_day"]
        if expect == "":
            suppressed.append(str(key))     # breakdown was suppressed (see parse_county_file)
            continue
        got = p.get(key)
        if got != expect:
            bad += 1
            if bad <= 15:
                print(f"   MISMATCH [{label}]: {key[1:]}: precincts={got} county={expect}")
    print(f"   {label} mismatches: {bad}")
    if suppressed:
        print(f"   ({len(suppressed)} row(s) skipped: breakdown suppressed for source over/under corrections: {suppressed})")


print("\n-- validation 1: precinct election-night sums vs county file rows (general)")
general_county_rows = {c: parse_county_file(f"{c}_General_2004.csv") for c in COUNTIES}
compare("general", gen_rows, sum(general_county_rows.values(), []))

print("\n-- validation 2: primary precinct sums vs county file rows")
primary_county_rows = []
for c in COUNTIES:
    for suffix in PRIMARY_COUNTY_SUFFIXES:
        fn = f"{c}_{suffix}.csv"
        if suffix.startswith("NonPartisan") and not os.path.exists(f"{SRC}/{fn}"):
            continue
        primary_county_rows.extend(parse_county_file(fn))
compare("primary", prim_rows, primary_county_rows)

print("\n-- validation 3: ballot questions, precinct sums vs county files (election night)")
q_prec = collections.Counter()
for r in gen_rows:
    if r["office"].startswith("Ballot Question"):
        q_prec[(r["county"], r["office"], r["candidate"])] += r["votes"]
bad = 0
for c in COUNTIES:
    fn = f"{c}_Questions_General_2004.csv"
    if not os.path.exists(f"{SRC}/{fn}"):
        continue
    for r in read_csv(fn):
        county = COUNTY_NAMES[clean(r["County"]).zfill(2)]
        office = question_office(r["Question"])
        for cand, expect in (("Yes", votes_int(r["Election Night Votes"])),
                             ("No", votes_int(r["Election Night Votes Against"]))):
            got = q_prec.get((county, office, cand))
            if (got or 0) != expect:
                bad += 1
                if bad <= 10:
                    print(f"   MISMATCH: {county} | {office} | {cand}: precincts={got} county={expect}")
print(f"   question EN mismatches: {bad}")
