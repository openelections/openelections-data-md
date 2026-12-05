# 2020 Maryland General Election — validation notes

Election date: November 3, 2020 (Presidential).

## Source

Maryland State Board of Elections 2020 general election data files
(https://elections.maryland.gov/elections/archive/2020/election_data/index.html):

- `{County}_County_2020_General.csv`
      → `20201103__md__general__county.csv` (races + ballot questions)
- `{County}_Questions_County_2020.csv`
      → ballot questions in `20201103__md__general__county.csv`
- `{County}_By_Precinct_2020_General.csv`
      → `counties/20201103__md__general__<county>__precinct.csv` and the
        statewide file `20201103__md__general__precinct.csv` (an exact
        concatenation of the per-county precinct files)
- `{County}_Questions_Precinct_2020.csv`
      → ballot questions in the same per-county precinct files

## Transform notes

- Output headers: `county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day`
- Precinct identity comes as separate "Election District" and "Election
  Precinct" columns in 2020; they are joined as `<district>-<precinct>`
  (e.g. `001-000`) to match the convention of the other years in this repo.
- `votes` = `early_voting` + `mail` + `provisional` + `election_day`, where
  `mail` = "By Mail Votes" + "By Mail 2 Votes".
- Judicial retention races (appellate judges, the only source rows with both
  FOR and AGAINST votes; party is recorded by SBE as "BOT") are emitted as two
  rows per candidate: `<name> - Yes` / `<name> - No`.
- Ballot questions are included in the same files as candidate races, with
  `office` = `Ballot Question <N>` (state questions `1`/`2`, county questions
  lettered), `candidate` = `Yes`/`No`.  The source's "3rd option" columns are
  empty throughout and were dropped.

## Discrepancies

Small source-level gaps between SBE's own precinct rows and county files
(precinct sums short of county totals; all other candidates/rows match):
- Calvert, President write-ins: 248 vs 247 (1 vote)
- Frederick, Judge Special Appeals 03 "Graeff - Yes": 96,756 vs 96,761;
  Judge Special Appeals At Large "Wells - Yes": 98,063 vs 98,066
- Montgomery, Judge Special Appeals 07 "Gould - Yes": 367,236 vs 367,243;
  At Large "Wells - Yes": 386,143 vs 386,150
- Washington, Judge Special Appeals 03 "Graeff - Yes": 44,038 vs 44,041;
  At Large "Wells - Yes": 44,657 vs 44,671
Also note SBE's statewide `All_State_2020_General.csv` omits Harford County
(county 13) rows entirely; the county-level file here covers Harford from the
county source file.

## Cross-checks

- Statewide totals computed by summing the county-level file match SBE's
  `All_State_2020_General.csv` exactly (e.g., Biden/Warren… — President:
  Joe Biden 1,985,023, Donald J. Trump 976,414 — the certified totals).
- Statewide question totals match the sum of the congressional-district cells
  in SBE's `Questions_State_Congressional_Districts_2020.csv` exactly.
- Passes all four openelections-data-tests (v2.2.0): file_format,
  duplicate_entries, missing_values, vote_breakdown_totals.
