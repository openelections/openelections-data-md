# 2024 Maryland General Election — validation notes

Election date: November 5, 2024 (Presidential).

## Source

Maryland State Board of Elections 2024 general election data files
(https://elections.maryland.gov/elections/archive/2024/election_data/index.html),
`PG24_` prefix:

- `PG24_{01..24}CountyResults.csv` → `20241105__md__general__county.csv`
- `PG24_{01..24}QuestionResults.csv` → ballot questions in `20241105__md__general__county.csv`
- `PG24_{01..24}PrecinctsResults.csv` → `counties/20241105__md__general__<county>__precinct.csv`
      and the single statewide file `20241105__md__general__precinct.csv`
      (an exact concatenation of the per-county precinct files)
- `PG24_{01..24}QuestionbyPrecinctsResults.csv` → ballot questions in the same per-county precinct files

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
  `office` = `Ballot Question <N>` (state questions numbered, county questions
  lettered, so the labels are unambiguous within a county) and
  `candidate` = `Yes` (source FOR votes) / `No` (source AGAINST votes).
  Question text is not included in the SBE data files.
- `Total Votes` (and `Total Votes Against`) in the source county-level files
  were verified to equal the sum of the output vote methods for every row;
  all rows matched.

## Discrepancies

None found: for every county, race, and question, the sum of precinct rows
matched the SBE county-level file exactly.

## Cross-checks

- Statewide totals computed by summing the county-level file match SBE's
  `PG24_LegislativeBreakDown.csv` and `PG24_CongressionalBreakDown.csv`
  exactly.
- Passes all four openelections-data-tests (v2.2.0): file_format,
  duplicate_entries, missing_values, vote_breakdown_totals.
