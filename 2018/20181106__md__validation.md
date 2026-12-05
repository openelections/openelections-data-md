# 2018 Maryland General Election — validation notes

Election date: November 6, 2018 (Gubernatorial).

## Source

Maryland State Board of Elections 2018 general election data files
(https://elections.maryland.gov/elections/archive/2018/election_data/index.html):

- `{County}_County_2018_General.csv`
      → `20181106__md__general__county.csv` (races + ballot questions)
- `{County}_Questions_County_2018.csv`
      → ballot questions in `20181106__md__general__county.csv`
- `{County}_By_Precinct_2018_General.csv`
      → `counties/20181106__md__general__<county>__precinct.csv` and the
        statewide file `20181106__md__general__precinct.csv` (an exact
        concatenation of the per-county precinct files)
- `{County}_Questions_Precinct_2018.csv`
      → ballot questions in the same per-county precinct files

See the primary validation note (`20180626__md__validation.md`) for the
2018 precinct-files limitation:
2018 precinct files carry only Election Night votes, so precinct rows have
`election_day` only and 0 in the other vote methods.

## Transform notes

- Output headers: `county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day`
- County-file mapping: `mail` = "Absentees Votes" + "2nd Absentees Votes";
  `election_day` = "Election Night Votes"; `Total Votes` verified to equal the
  sum for every row.
- Judicial retention races (appellate judges; party "BOT") are emitted as two
  rows per candidate, `<name> - Yes` / `<name> - No`, at both county and
  precinct level (precinct rows use the election-night For/Against columns).
- Ballot questions are included in the same files as candidate races with
  `office` = `Ballot Question <N>` and `candidate` = `Yes`/`No`.  Wicomico
  County Question A (2018) had a genuine third ballot option, recorded in
  SBE's "3rd option" columns; it is emitted as an additional `3rd Option`
  candidate row (county totals 9,513 votes in all vote methods).  The "3rd
  option" columns are empty for every other question.
- Four `#NULL#` cells in Baltimore City's precinct file (write-in candidates
  Stanley Brandford and Lih Young in four precincts) were treated as 0 votes.
- District numbers normalized (e.g., appellate district `03` → `3`).

## Discrepancies (county election-night votes vs summed precinct election-night rows)

All named candidates and all other rows match exactly; the "Yes" rows of the
appellate-judge retention races differ slightly in 8 counties, ranging from 5
to 47 votes (Baltimore County ×2, Dorchester ×2, Frederick ×3 incl. Judge of
Court of Appeals Getty, Montgomery ×2, Prince George's ×2, Somerset ×2,
Washington ×2).  Same pattern as the write-in/judge gaps documented for other
years; SBE's own county and precinct exports disagree by these small amounts.
The county-level file uses SBE's county totals and the precinct files use
SBE's precinct rows.

## Source-defect note (statewide breakdown files)

As with the primary, SBE's `State_Legislative_Districts_2018_General.csv` and
`Questions_State_Congressional_Districts_2018.csv` files understate totals
(e.g., Governor: Hogan 1,275,644 in the certified results and in the county
files here, but only ~894,050 summed from the breakdown file) and were not
used as cross-checks.

## Cross-checks

- Certified statewide totals match the county-level file exactly
  (Governor: Larry Hogan 1,275,644; Ben Jealous 1,002,639).
- The 16 county-vs-precinct differences are itemized under Discrepancies.
- Passes all four openelections-data-tests (v2.2.0): file_format,
  duplicate_entries, missing_values, vote_breakdown_totals.
