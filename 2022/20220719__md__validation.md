# 2022 Maryland Primary Election — validation notes

Election date: July 19, 2022 (Gubernatorial Primary).

## Source

Maryland State Board of Elections 2022 primary election data files
(https://elections.maryland.gov/elections/archive/2022/election_data/index.html),
`GP22_` prefix, per party (Democratic / Republican / Non-Partisan):

- `GP22_{01..24}<Democratic|Republican|Non-Partisan>Results.csv`
      → `20220719__md__primary__county.csv`
- `GP22_{01..24}Precincts<Democratic|Republican|NonPartisan>.csv`
      → `counties/20220719__md__primary__<county>__precinct.csv` and the
        single statewide file `20220719__md__primary__precinct.csv` (an exact
        concatenation of the per-county precinct files)

The statewide `*_BreakDown` (by legislative / congressional district) and
councilmanic / commissioner cross-tab files were not converted.  Non-partisan
files exist only for counties with nonpartisan primary contests (board of
education, etc.).

## Transform notes

- Output headers: `county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day`
  (`precinct` as the second column in the precinct files).
- `votes` = `early_voting` + `mail` + `provisional` + `election_day`, where `mail`
  is the sum of the source's "Mail-In Ballot 1" and "Mail-In Ballot 2" vote types.
- `Total Votes` in the source county-level files were verified to equal the sum
  of the four output vote methods for every row; all rows matched.
- District normalization: SBE's primary precinct files stamp at-large county
  offices with the two-digit county code as the "Office District" while the
  county-level files leave the district blank.  Precinct rows for offices whose
  entire race is at-large were normalized to a blank district (real districts
  that coincide with a county code were left untouched).
- No ballot questions occur in the primary.

## Discrepancies

None found: for every county, party, race, and candidate, the sum of precinct
rows matched the SBE county-level file exactly.

## Cross-checks

- Statewide totals computed by summing the county-level file match SBE's
  `GP22_LegislativeBreakDown{Democratic,Republican,Non-Partisian}.csv` exactly.
- Passes all four openelections-data-tests (v2.2.0): file_format,
  duplicate_entries, missing_values, vote_breakdown_totals.
