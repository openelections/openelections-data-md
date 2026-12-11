"""Convert official Maryland SBE 2006 election data CSVs to OpenElections format.

Source files (https://elections.maryland.gov/elections/archive/2006/election_data/):
  - Per-county *_By_Precinct_2006_General.csv (2006 publishes no statewide All_By_Precinct file)
  - Per-county *_By_Precinct_{Democratic,Republican,NonPartisan}_2006_Primary.csv
    (Allegany's NonPartisan precinct file is spelled "by_precinct")
  - *_Questions_County_2006.csv and *_Questions_Precinct_2006.csv (general ballot questions)

Outputs (OpenElections MD conventions):
  20060912__md__primary__precinct.csv   county,precinct,office,district,candidate,party,votes
  20061106__md__general__precinct.csv   county,precinct,office,district,candidate,party,votes
  20060912__md__primary__county.csv     county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day
  20061106__md__general__county.csv     county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day

Notes:
  * Precinct data carries only "Election Night Votes" (no early/absentee/provisional breakdown at
    precinct level), so precinct rows are election-day votes only and won't sum to county totals.
  * County files report the full canvass: election night, absentees (1st + 2nd canvass, merged
    into "mail"), provisional; "votes" = Total Votes. There are no Early Votes columns — early
    voting in Maryland began in 2010 — so early_voting is left blank.
  * There is no presidential race (gubernatorial year), so no blank-vs-per-district duplication
    in the county files; the presidential-collapse step below runs but drops nothing.
  * Judicial retention races (Yes/Against columns in the general) are split into "<judge>" and
    "<judge> - No" rows.
  * Ballot questions (general only) are appended as office "Ballot Question N"/"Ballot Question A"
    rows with candidates Yes / No.
  * The general precinct files reuse the "Other Write-Ins" once per contest district within a
    precinct (e.g. county commissioner), which the dedupe rule keeps as genuine contest instances.
  * The ballot-question files carry no "3rd option" columns (first introduced in 2016).
  * Some countywide questions are split by councilmanic district in the source, giving office
    names like "Ballot Question A 001 000" (same convention as the 2016 outputs).
  * Known source discrepancies (precinct-file sums differ from the county file's election-night
    column; both published values are kept): Allegany Gov "John J. Simmins" write-in (0 vs 1),
    Anne Arundel U.S. Senator "Other Write-Ins" (58 vs 59), Anne Arundel U.S. Congress D5 Peter
    Kuhnert (98 vs 85) and "Other Write-Ins" (138 vs 141), Howard Gov "John J. Simmins" write-in
    (17 vs 19), Howard Sheriff "Charles Chuck Cave" (2634 vs 2456) and "Other Write-Ins" (380 vs
    558 — the two offsets cancel), St. Mary's U.S. Senator "Lih Young" (5 vs 4), Wicomico County
    Executive "Other Write-Ins" (36 vs 25), Worcester County Commissioner D6 Tom A. Cetola (474
    vs 488) and "Other Write-Ins" (17 vs 3 — the two offsets cancel).

  * Known source discrepancies (precinct-file sums differ from the county file's election-night
    column; both published values are kept): Caroline "Other Write-Ins" U.S. Senator (12 vs 10),
    Harford Joseph Leonard Delozier Pres County Council (432 vs 433).

Usage: python3 -I md_2006_results.py [src_dir] [out_dir]
"""

import csv
import os
import re
import sys
import collections

SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/md2006dl"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/Users/dwillis/code/openelections-data-md/2006"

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
    "Kent", "Montgomery", "Prince_Georges", "Queen_Annes", "Somerset", "St._Marys", "Talbot",
    "Washington", "Wicomico", "Worcester",
]

COUNTY_CODE = {v: k for k, v in COUNTY_NAMES.items()}


def norm_district(s):
    """Normalize numeric Office District values: Anne Arundel's precinct files use unpadded
    districts ("3") while its county file uses "03" for Congress and "001" for County Council,
    so numeric districts become plain integers ("3") on both sides to keep the levels joinable."""
    s = clean(s)
    return str(int(s)) if s.isdigit() else s


def county_name(file_stem):
    """'Prince_Georges' -> "Prince George's"; 'Baltimore' -> 'Baltimore County'."""
    name = file_stem.replace("_", " ").replace(".", "")
    name = (name.replace("Prince Georges", "Prince George's")
                .replace("Queen Annes", "Queen Anne's")
                .replace("St Marys", "St. Mary's"))
    if name == "Baltimore":
        name = "Baltimore County"
    return name


ws = re.compile(r"\s{2,}")


def clean(s):
    return ws.sub(" ", s).strip()


def votes_int(s):
    s = clean(s)
    if not s or s.upper() == "#NULL#":     # SBE uses #NULL# for empty/no-report cells (county files)
        return 0
    return int(float(s))


def read_csv(fn):
    with open(f"{SRC}/{fn}", encoding="cp1252") as f:
        return list(csv.DictReader(f))


def question_office(number):
    return f"Ballot Question {clean(number)}"


# ---------------------------------------------------------------- precinct files

def parse_precinct_files(files):
    rows = []
    for fn in files:
        for r in read_csv(fn):
            against_col = "Election Night Votes Against"
            rows.append({
                # most files use two-digit county codes but Anne Arundel's general precinct
                # file uses "2", so normalize before lookup
                "county": COUNTY_NAMES[clean(r["County"]).zfill(2)],
                "precinct": f"{clean(r['Election District'])}-{clean(r['Election Precinct'])}",
                "office": clean(r["Office Name"]),
                "district": norm_district(r.get("Office District", "")),
                "candidate": clean(r["Candidate Name"]),
                "party": clean(r.get("Party", "")),
                "cong": clean(r.get("Cong", "")) or clean(r.get("Legs", "")),
                "votes": votes_int(r["Election Night Votes"]),
                # Anne Arundel's general precinct rows are short, ending before the Against
                # column, so the field can be None
                "against": votes_int(r[against_col]) if clean(r.get(against_col) or "") else None,
            })
    return rows


def dedupe(rows):
    """Collapse the one duplicate pattern that exists in these files: a candidate reported twice in
    a precinct, once with a blank Office District and once with the contest's district, carrying
    identical votes. (The 2006 general precinct files have 638 multi-row groups, all 'Other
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


def precinct_output_rows(rows):
    out = []
    for r in rows:
        out.append([r["county"], r["precinct"], r["office"], r["district"], r["candidate"],
                    r["party"], r["votes"]])
        if r["against"]:
            out.append([r["county"], r["precinct"], r["office"], r["district"],
                        f"{r['candidate']} - No", r["party"], r["against"]])
    return out


PRIMARY_PRECINCT_FILES = []
for c in COUNTIES:
    PRIMARY_PRECINCT_FILES.append(f"{c}_By_Precinct_Democratic_2006_Primary.csv")
    PRIMARY_PRECINCT_FILES.append(f"{c}_By_Precinct_Republican_2006_Primary.csv")
    fn = f"{c}_By_Precinct_NonPartisan_2006_Primary.csv"
    if not os.path.exists(f"{SRC}/{fn}"):
        fn = f"{c}_by_precinct_NonPartisan_2006_Primary.csv"   # Allegany's file uses this lowercase spelling
    if os.path.exists(f"{SRC}/{fn}"):
        PRIMARY_PRECINCT_FILES.append(fn)   # only counties with a board-of-education primary have this file

print("parsing primary precinct files...")
prim_rows = dedupe(parse_precinct_files(PRIMARY_PRECINCT_FILES))
print(f"primary: {len(prim_rows)} unique rows")

print("parsing general precinct files...")
gen_rows = dedupe(parse_precinct_files([f"{c}_By_Precinct_2006_General.csv" for c in COUNTIES]))
print(f"general: {len(gen_rows)} unique rows")

# Ballot questions at precinct level (general election only); rows ordered Yes, No.
for c in COUNTIES:
    for r in read_csv(f"{c}_Questions_Precinct_2006.csv"):
        county = COUNTY_NAMES[clean(r["County"])]
        office = question_office(r["Question Number"])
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

PRIMARY_COUNTY_SUFFIXES = ["Democratic_2006_Primary", "Republican_2006_Primary",
                           "NonPartisan_2006_Primary"]


def parse_county_file(fn, collapse_president=False):
    """Per-candidate rows from a *_County_*.csv. Retention judges (and other for/against rows)
    get an extra '<name> - No' row.

    Negative breakdown components (a canvass over/under correction) are replaced by blank cells;
    the (positive) Total Votes column is kept. The 2006 files have no Early Votes column."""
    def breakdown(against=False):
        suffix = " Against" if against else ""
        vals = {
            "early_voting": "",
            "election_day": votes_int(r[f"Election Night Votes{suffix}"]),
            "mail": votes_int(r[f"Absentees Votes{suffix}"]) + votes_int(r[f"2nd Absentees Votes{suffix}"]),
            "provisional": votes_int(r[f"Provisional Votes{suffix}"]),
        }
        if any(v < 0 for k, v in vals.items() if k != "early_voting"):
            return {"votes": votes_int(r[f"Total Votes{suffix}"]),
                    "early_voting": "", "election_day": "", "mail": "", "provisional": ""}
        return {"votes": votes_int(r[f"Total Votes{suffix}"]), **vals}

    rows = []
    for r in read_csv(fn):
        base = {
            "office": clean(r["Office Name"]),
            "district": norm_district(r["Office District"]),
            "party": clean(r["Party"]),
            "candidate": clean(r["Candidate Name"]),
        }
        # Some cycles' files use "0" (not blank) in the Against columns of write-in rows; only
        # treat a row as for/against (judge retention) when some Against cell is nonzero.
        if any(clean(r[k]) not in ("", "0") for k in r if k.endswith("Against")):
            rows.append({**base, "candidate": f"{base['candidate']} - No",
                         "breakdown": breakdown(True)})
        rows.append({**base, "breakdown": breakdown()})
    if collapse_president:
        rows, _ = _collapse_blank_plus_filled(rows)
    return rows


def _collapse_blank_plus_filled(rows):
    """County primary files report the presidential contest twice per candidate: once with a blank
    Office District (the countywide total) and once grouped by congressional district. In
    single-district counties the filled copies duplicate the county total; in multi-district ones
    (e.g. Anne Arundel) they partition it. Either way the blank-district row is the authoritative
    county total, so the filled copies are dropped."""
    by_party = collections.defaultdict(list)
    for r in rows:
        if r["office"] == "President - Vice Pres":
            by_party[r["party"]].append(r)
    dropped = 0
    for party, group in by_party.items():
        if not any(r["district"] == "" for r in group):
            print(f"  WARNING: no blank-district presidential row for party {party}; keeping all rows")
            continue
        rows = [r for r in rows if not (r["office"] == "President - Vice Pres"
                                        and r["party"] == party and r["district"] != "")]
        dropped += len(group) - sum(1 for r in group if r["district"] == "")
    return rows, dropped


primary_county, general_county = [], []
for c in COUNTIES:
    county = county_name(c)
    for suffix in PRIMARY_COUNTY_SUFFIXES:
        fn = f"{c}_County_{suffix}.csv"
        if suffix.startswith("NonPartisan") and not os.path.exists(f"{SRC}/{fn}"):
            continue      # only counties with a board-of-education (or local nonpartisan) primary have this file
        for r in parse_county_file(fn, collapse_president=True):
            primary_county.append([county, r["office"], r["district"], r["party"], r["candidate"], *r["breakdown"].values()])
    for r in parse_county_file(f"{c}_County_2006_General.csv"):
        general_county.append([county, r["office"], r["district"], r["party"], r["candidate"], *r["breakdown"].values()])

# Ballot questions at county level (general only). The statewide questions appear in every
# county file tagged county "00"; local questions are tagged with the county's code.
for c in COUNTIES:
    county = county_name(c)
    code = COUNTY_CODE[county]
    for r in read_csv(f"{c}_Questions_County_2006.csv"):
        tag = clean(r["County"])
        if tag not in ("00", code):
            print(f"  WARNING: unexpected county tag {tag!r} in {c} questions file")
        if tag == "00":
            continue     # statewide question: covered per-county in the precinct file; no statewide county rows
        office = question_office(r["Question Number"])
        yes = [votes_int(r["Total Votes"]), "",
               votes_int(r["Absentees Votes"]) + votes_int(r["2nd Absentees Votes"]),
               votes_int(r["Provisional Votes"]), votes_int(r["Election Night Votes"])]
        no = [votes_int(r["Total Votes Against"]), "",
              votes_int(r["Absentees Votes Against"]) + votes_int(r["2nd Absentees Votes Against"]),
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

prim_out = sorted(precinct_output_rows(prim_rows),
                  key=lambda r: (county_order[r[0]], r[1], r[2], r[3], r[4]))
gen_out = sorted(precinct_output_rows(gen_rows),
                 key=lambda r: (county_order[r[0]], r[1], r[2], r[4]))

if not os.path.exists(OUT):
    os.makedirs(OUT)

with open(f"{OUT}/20060912__md__primary__precinct.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(precinct_header)
    w.writerows(prim_out)

with open(f"{OUT}/20061106__md__general__precinct.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(precinct_header)
    w.writerows(gen_out)

with open(f"{OUT}/20060912__md__primary__county.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(county_header)
    w.writerows(primary_county)

with open(f"{OUT}/20061106__md__general__county.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(county_header)
    w.writerows(general_county)
print("done")

# ---------------------------------------------------------------- validation

# County rows in the output shape (county, office, district, party, candidate, votes, ...).
# Compare precinct election-night sums against the county files' election-day column, keyed on
# office + district + candidate + party (judges are listed per appellate district, "Other
# Write-Ins" per congressional/BOE district, circuit judges per party in primaries).


def compare(label, rows, county_rows):
    p = collections.Counter()
    for r in rows:
        p[(r["county"], r["office"], r["district"], r["candidate"], r["party"])] += r["votes"]
        if r["against"]:
            p[(r["county"], r["office"], r["district"], f"{r['candidate']} - No", r["party"])] += r["against"]
    bad = 0
    suppressed = []
    for county, frows in county_rows.items():
        for r in frows:
            key = (county, r["office"], r["district"], r["candidate"], r["party"])
            expect = r["breakdown"]["election_day"]
            if expect == "":
                suppressed.append(str(key))     # breakdown was suppressed (see parse_county_file)
                continue
            got = p.get(key)
            if got != expect:
                bad += 1
                if bad <= 15:
                    print(f"   MISMATCH [{label}]: {key}: precincts={got} county={expect}")
    print(f"   {label} mismatches: {bad}")
    if suppressed:
        print(f"   ({len(suppressed)} row(s) skipped: breakdown suppressed for source over/under corrections: {suppressed})")


print("\n-- validation 1: precinct election-night sums vs county file rows (general)")
general_county_rows = {county_name(c): parse_county_file(f"{c}_County_2006_General.csv")
                       for c in COUNTIES}
compare("general", gen_rows, general_county_rows)

print("\n-- validation 2: primary precinct sums vs county file rows")
primary_county_rows = {}
for c in COUNTIES:
    frows = []
    for suffix in PRIMARY_COUNTY_SUFFIXES:
        fn = f"{c}_County_{suffix}.csv"
        if suffix.startswith("NonPartisan") and not os.path.exists(f"{SRC}/{fn}"):
            continue
        frows.extend(parse_county_file(fn, collapse_president=True))
    primary_county_rows[county_name(c)] = frows
compare("primary", prim_rows, primary_county_rows)

print("\n-- validation 3: ballot questions, precinct sums vs county files (election night)")
q_prec = collections.Counter()
for r in gen_rows:
    if r["office"].startswith("Ballot Question"):
        q_prec[(r["county"], r["office"], r["candidate"])] += r["votes"]
bad = 0
for c in COUNTIES:
    county = county_name(c)
    for r in read_csv(f"{c}_Questions_County_2006.csv"):
        if clean(r["County"]) in ("00", ""):
            continue
        office = question_office(r["Question Number"])
        for cand, expect in (("Yes", votes_int(r["Election Night Votes"])),
                             ("No", votes_int(r["Election Night Votes Against"]))):
            got = q_prec.get((county, office, cand))
            if (got or 0) != expect:
                bad += 1
                if bad <= 10:
                    print(f"   MISMATCH: {county} | {office} | {cand}: precincts={got} county={expect}")
print(f"   question EN mismatches: {bad}")
