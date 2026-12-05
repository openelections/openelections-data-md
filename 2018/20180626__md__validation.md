# 2018 Maryland Primary Election — validation notes

Election date: June 26, 2018 (Gubernatorial Primary).

## Source

Maryland State Board of Elections 2018 primary election data files
(https://elections.maryland.gov/elections/archive/2018/election_data/index.html):

- `{County}_County_{Democratic|Republican|NonPartisan}_2018_Primary.csv`
      → `20180626__md__primary__county.csv`
- `{County}_By_Precinct_{Democratic|Republican|NonPartisan}_2018_Primary.csv`
      → `counties/20180626__md__primary__<county>__precinct.csv` and the
        statewide file `20180626__md__primary__precinct.csv` (an exact
        concatenation of the per-county precinct files)

## Important limitation

SBE's 2018 precinct files contain only Election Night votes — early voting,
absentee and provisional votes are not attributed by precinct in the 2018
exports.  Precinct rows (primary and general) therefore carry
`election_day` = election night votes and 0 in `early_voting`/`mail`/
`provisional`; the county-level file carries the full vote-method breakdown.

## Transform notes

- Output headers: `county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day`
- County-file mapping: `mail` = "Absentees Votes" + "2nd Absentees Votes";
  `election_day` = "Election Night Votes"; `early_voting` and `provisional`
  as named.  `Total Votes` verified to equal the sum for every row.
- District normalization: congressional-district-allocated races are labeled
  `1`–`8` in some files and `01`–`08` in others; normalized to no leading
  zeros.

## Source-defect note (statewide breakdown files)

SBE's `State_Legislative_Districts_{party}_2018_Primary.csv` and
`State_Congressional_Districts_{party}_2018_Primary.csv` files are internally
partial and understate totals (e.g., CD-6 Democratic: David Trone 17,484 in
the breakdown file vs 24,103 summed from the county files — 24,103 is the
certified result).  They were therefore not used as cross-checks, and the
statewide totals in the county-level file (e.g., Ben Jealous 231,895) match
the certified results.

## Discrepancies

None found: for every county, party, race, and candidate, the sum of precinct
election-night rows matched the county file's election-night votes exactly.

## Cross-checks

- Certified statewide totals (e.g., Governor-Lt. Governor DEM primary:
  Ben Jealous 231,895) match the county-level file exactly.
- Passes all four openelections-data-tests (v2.2.0): file_format,
  duplicate_entries, missing_values, vote_breakdown_totals.
