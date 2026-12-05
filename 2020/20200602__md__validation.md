# 2020 Maryland Primary Election — validation notes

Election date: June 2, 2020 (Presidential Primary; postponed from April 28 due
to COVID-19 and conducted primarily by mail).

## Source

Maryland State Board of Elections 2020 election data files
(https://elections.maryland.gov/elections/archive/2020/election_data/index.html):

- `{County}_County_{Democratic|Republican}_2020_Primary.csv` (all jurisdictions)
      → `20200602__md__primary__county.csv`
- `{County}_County_NonPartisan_2020_Primary.csv` (11 counties with nonpartisan
  contests, e.g. board of education)
      → also rows in `20200602__md__primary__county.csv`

## Important scope note

SBE states that the 2020 primary was "conducted primarily by mail and precinct
results are not available."  No precinct-level primary data exist in the SBE
archive, so no `20200602__md__primary__precinct.csv` or per-county precinct
files are produced for the primary — only county-level results.

## Transform notes

- Output headers: `county,office,district,party,candidate,votes,early_voting,mail,provisional,election_day`
- 2020 primary files report three vote methods only: `Vote By Mail` →
  `mail`, `In Person Voting` → `election_day`, `Provisional` →
  `provisional`; `early_voting` is 0 (no early voting was offered; the
  election was a mostly-mail vote-center election).
- District normalization: congressional-district-allocated races (presidential
  delegates/alternates) are labeled `1`–`8` in some county files and `01`–
  `08` in others; all numeric districts were normalized to no leading zeros
  (e.g., `01` → `1`).
- Counties with no partisan primary contests in a party simply contribute no
  rows; nothing was dropped.
- A few files contain Latin-1 bytes (accented candidate names); they are
  decoded accordingly.

## Discrepancies

None found.  Statewide sums of the county-level file match SBE's
`All_State_{Democratic,Republican,NonPartisan}_2020_Primary.csv` statewide
rows exactly, and all per-county rows present in those files match the county
files (SBE omits whole counties from the All_State files where a party had no
contests; those counties contribute no keys).

## Cross-checks

- Passes all four openelections-data-tests (v2.2.0): file_format,
  duplicate_entries, missing_values, vote_breakdown_totals.
