# 2026 Maryland Primary Election — validation notes

Election date: June 23, 2026 (Gubernatorial Primary).

## Source

Maryland State Board of Elections 2026 primary election data files
(https://elections.maryland.gov/elections/2026/election_data/index.html),
`GP26_` prefix, per party (Democratic / Republican / Non-Partisan):

- `GP26_{01..24}<Democratic|Republican|Non-Partisan>Results.csv`
      → `20260623__md__primary__county.csv`
- `GP26_{01..24}Precincts<Democratic|Republican|NonPartisan>.csv`
      → `counties/20260623__md__primary__<county>__precinct.csv` and the
        single statewide file `20260623__md__primary__precinct.csv` (an exact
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
  offices (County Executive, County Commissioner, Clerk Circuit Court, Register
  of Wills, Sheriff, State's Attorney, Judge Orphans' Court, central committee)
  with the two-digit county code as the "Office District" while the county-level
  files leave the district blank.  Precinct rows for offices whose entire race
  is at-large (every precinct district is the county code and the county-level
  file has it blank) were normalized to a blank district so that precinct and
  county rows share one convention.  Real districts that coincide with a county
  code (e.g., Legislative District 01 in Allegany, where the code is also 01)
  were left untouched.
- No ballot questions occur in the primary.  There are no write-in or
  For/Against (retention) structures in the primary data, so no special rows.

## Discrepancies

None found: for every county, party, race, and candidate, the sum of precinct
rows matched the SBE county-level file exactly.

## Cross-checks

- Statewide totals computed by summing the county-level file match SBE's
  `GP26_LegislativeBreakDownDemocratic.csv`, `GP26_LegislativeBreakDownRepublican.csv`,
  and `GP26_LegislativeBreakDownNon-Partisian.csv` exactly (e.g., the
  gubernatorial primary statewide totals match the official results page:
  Moore/Miller 558,768 DEM; Felber/Lytes 74,312 DEM).
- Passes all four openelections-data-tests (v2.2.0): file_format,
  duplicate_entries, missing_values, vote_breakdown_totals.
