# 2022 Maryland General Election — validation notes

Election date: November 8, 2022 (Gubernatorial).

## Source

Maryland State Board of Elections 2022 general election data files
(https://elections.maryland.gov/elections/archive/2022/election_data/index.html),
`GG22_` prefix:

- `GG22_{01..24}CountyResults.csv` → `20221108__md__general__county.csv`
- `GG22_{01..24}QuestionResults.csv` → ballot questions in `20221108__md__general__county.csv`
- `GG22_{01..24}PrecinctsResults.csv` → `counties/20221108__md__general__<county>__precinct.csv`
      and the single statewide file `20221108__md__general__precinct.csv`
      (an exact concatenation of the per-county precinct files)
- `GG22_{01..24}QuestionbyPrecinctsResults.csv` → ballot questions in the same per-county precinct files

The statewide `*_BreakDown` (by legislative / congressional district) and
councilmanic / commissioner cross-tab files were not converted.

## Transform notes

- Output headers: `county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day`
  (`precinct` as the second column in the precinct files).
- `votes` = `early_voting` + `mail` + `provisional` + `election_day`, where `mail`
  is the sum of the source's "Mail-In Ballot 1" and "Mail-In Ballot 2" vote types.
- Judicial retention races (the only source rows with both FOR and AGAINST
  votes) are emitted as two rows per candidate: `<name> - Yes` and
  `<name> - No` (following the openelections-data-il convention for retention
  races).
- Ballot questions are included in the same files as candidate races, with
  `office` = `Ballot Question <N>` (state questions numbered 1–5, county
  questions lettered, so the labels are unambiguous within a county) and
  `candidate` = `Yes` (source FOR votes) / `No` (source AGAINST votes).
  Question text is not included in the SBE data files.
- `Total Votes` (and `Total Votes Against`) in the source county-level files
  were verified to equal the sum of the output vote methods for every row;
  all rows matched.

## Discrepancies

- Talbot County, Board of Education districts 001 and 003 ("Other Write-Ins"):
  the SBE precinct-level rows sum to 1 and 0 votes, while SBE's county-level
  file reports 2 and 6.  All named-candidate rows match exactly (e.g., Joe B.
  Mowery, Sr. 404; Amy R. Dodson 1,387).  The county-level file uses SBE's
  county totals and the precinct files use SBE's precinct rows, so the two
  differ for these write-in rows.  (Same kind of small source-level write-in
  gap seen in Cecil County in the 2026 general.)

## Cross-checks

- Statewide totals computed by summing the county-level file match SBE's
  `GG22_LegislativeBreakDown.csv` exactly (e.g., Governor: Wes Moore and
  Aruna Miller 1,293,944 — the certified total).
- Passes all four openelections-data-tests (v2.2.0): file_format,
  duplicate_entries, missing_values, vote_breakdown_totals.
