# 2026 Maryland General Election — validation notes

Election date: November 3, 2026 (Gubernatorial General).

## Source

Maryland State Board of Elections 2026 general election data files
(https://elections.maryland.gov/elections/2026/election_data/index.html),
`GG26_` prefix:

- `GG26_{01..24}CountyResults.csv` → `20261103__md__general__county.csv`
- `GG26_{01..24}QuestionResults.csv` → ballot questions in `20261103__md__general__county.csv`
- `GG26_{01..24}PrecinctsResults.csv` → `20261103__md__general__<county>__precinct.csv`
      (in `counties/`) and the single statewide file
      `20261103__md__general__precinct.csv` (an exact concatenation of the
      per-county precinct files)
- `GG26_{01..24}QuestionbyPrecinctsResults.csv` → ballot questions in the same per-county precinct files

The statewide `*_BreakDown` (by legislative / congressional district) and
councilmanic / commissioner cross-tab files were not converted.

## Transform notes

- Output headers: `county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day`
  (`precinct` as the second column in the precinct files).
- `votes` = `early_voting` + `mail` + `provisional` + `election_day`, where `mail`
  is the sum of the source's "Mail-In Ballot 1" and "Mail-In Ballot 2" vote types.
- Judicial retention races (the only source rows with both FOR and AGAINST
  votes; here "Appeals Judge MD at Lrg" and "MD Supreme Court") are emitted as
  two rows per candidate: `<name> - Yes` and `<name> - No` (following the
  openelections-data-il convention for retention races).
- Ballot questions are included in the same files as candidate races, with
  `office` = `Ballot Question <N>` (state questions are numbered 1–3, county
  questions are lettered A–N, so the labels are unambiguous within a county)
  and `candidate` = `Yes` (source FOR votes) / `No` (source AGAINST votes).
  Question text is not included in the SBE data files.
- The source repeats the `Other Write-Ins` row for circuit court races (one row
  per seat, undifferentiated); duplicated rows sharing the same
  precinct/office/district/party/candidate key were merged by summing votes —
  980 source rows merged (all zero/nonzero write-in pairs).
- `Total Votes` in the source county-level files were verified to equal the sum
  of the four output vote methods for every row; all rows matched.

## Discrepancies

- Cecil County, Board of Education district 003: the SBE county-level file
  reports Dominick F. Mannella, Jr. 13,055 and Joe Ferdinando 13,085, while the
  SBE precinct-level rows sum to 13,044 and 13,095 — an 11-vote difference
  between the two candidates between SBE's own county and precinct exports.
  The county-level file uses SBE's county totals; the precinct file uses SBE's
  precinct rows, so the two files differ accordingly for this race.

## Cross-checks

- For every county, race, and question, the sum of precinct rows matches the
  SBE county-level file, except the Cecil discrepancy above.
- Statewide totals computed by summing the county-level file match SBE's
  `GG26_LegislativeBreakDown.csv` (Governor/Lt. Governor, Comptroller,
  Attorney General) and `GG26_CongressionalBreakDown.csv` (U.S. Congress) and
  `GG26_AllQuestionsCongressionalBreakDown.csv` (state questions 1–3) exactly.
- Passes all four openelections-data-tests (v2.2.0): file_format,
  duplicate_entries, missing_values, vote_breakdown_totals.
