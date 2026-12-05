# 2024 Maryland Primary Election — validation notes

Election date: May 14, 2024 (Presidential Primary).

## Source

Maryland State Board of Elections 2024 primary election data files
(https://elections.maryland.gov/elections/archive/2024/election_data/index.html),
`PP24_` prefix, per party (Democratic / Republican / Non-Partisan):

- `PP24_{01..24}<Democratic|Republican|Non-Partisan>Results.csv`
      → `20240514__md__primary__county.csv`
- `PP24_{01..24}Precincts<Democratic|Republican|NonPartisan>.csv`
      → `counties/20240514__md__primary__<county>__precinct.csv` and the
        single statewide file `20240514__md__primary__precinct.csv` (an exact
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
- Presidential-race deduplication: the source reports the presidential primary
  twice per county and per precinct — a blank-"Office District" summary row
  plus identical rows attributed to the congressional district (the delegates
  for the race are allocated by congressional district).  The blank-district
  presidential rows were dropped, keeping the congressional-district rows, so
  the presidential race is reported once per precinct/county-CD and statewide
  totals are the sum of the CD rows (e.g., Uncommitted 66,168 DEM statewide).
  County-level rows carry the same convention: the congressional-district rows
  hold each county's share of the CD, and summing across counties reproduces
  the CD totals.
- District normalization: SBE's primary precinct files stamp at-large county
  offices with the two-digit county code as the "Office District" while the
  county-level files leave the district blank.  Precinct rows for offices whose
  entire race is at-large were normalized to a blank district (real districts
  that coincide with a county code were left untouched).
- No ballot questions occur in the primary.  Delegate races ("Democratic
  Delegates" / "Republican Delegates") are per congressional district and are
  included as ordinary candidate rows.

## Discrepancies

None found: for every county, party, race, and candidate, the sum of precinct
rows matched the SBE county-level file exactly.

## Cross-checks

- Statewide totals computed by summing the county-level file match SBE's
  `PP24_LegislativeBreakDown{Democratic,Republican,Non-Partisian}.csv` for all
  offices, and, for the presidential and delegate races, SBE's
  `PP24_CongressionalBreakDown{Democratic,Republican}.csv` per congressional
  district exactly.  (Note: SBE's legislative break-down file's presidential
  "Uncommitted" row omits the CD-1 and CD-2 cells; the congressional
  break-down file — used here — is complete.)
- Passes all four openelections-data-tests (v2.2.0): file_format,
  duplicate_entries, missing_values, vote_breakdown_totals.
