# Revision 1.1 — Philippine geographic directory

**16 December 2026 · CS-05 · `feature/post-presentation-revisions` · starting commit `e578513`**

The previous public filters read location names from scholarship records. Coordinators could type places, and applicants chose a province and typed a city or municipality. A location disappeared as a filter option whenever no program mentioned it. All three pages now share a complete, versioned directory independent of the scholarships table.

## Source and coverage audit

The [Philippine Statistics Authority PSGC release](https://psa.gov.ph/classification/psgc) for **30 September 2026**, published **12 October 2026** (reference 2026-331), is the reference for this revision. The [PSA API documentation](https://psa.gov.ph/classifications-api/psgc) specifies a token and listed versions through Q2 2024 at review time. No token-based PSA call was made.

The [existing GitLab service](https://psgc.gitlab.io/api/) is a third-party provider whose documentation dates its data to 30 June 2022. Separate live GET requests returned HTTP 200 for each collection. The responses were JSON arrays with nine-digit `code`, `name`, `psgc10DigitCode` and, where applicable, `regionCode`, `provinceCode` and `districtCode`. The HTTP Last-Modified dates were 27 August 2022.

| Live endpoint | 2022 entries | PSA 2026 Q3 | Bundled | Current codes absent from that old level |
|---|---:|---:|---:|---:|
| [Regions](https://psgc.gitlab.io/api/regions/) | 17 | 18 | 18 | 1 |
| [Provinces](https://psgc.gitlab.io/api/provinces/) | 81 | 82 | 82 | 6 |
| [Cities](https://psgc.gitlab.io/api/cities/) | 146 | 149 | 149 | 23 |
| [Municipalities](https://psgc.gitlab.io/api/municipalities/) | 1,488 | 1,493 | 1,493 | 107 |
| **Total** | **1,732** | **1,742** | **1,742** | **137** |

The last column compares exact ten-digit codes at the same level. Reassignments and conversions affect it. The [180-row comparison](psgc-provider-comparison.csv) links the releases by PSA correspondence code. Import code columns as text to retain leading zeros. Among 1,731 matched identifiers, 123 ten-digit codes changed, three municipalities became cities, and 26 labels differed after trimming and ignoring letter case. These categories overlap. Twenty-one old province links were omitted under the direct-region rule below. The old undivided Maguindanao has no current counterpart. New entries without old correspondence codes include Negros Island Region, both Maguindanao provinces and eight Special Geographic Area municipalities. Baliwag, Calaca and Carmona now appear as cities.

The [PSA workbook URL](https://psa.gov.ph/system/files/scd/PSGC-3Q-2026-Publication-Datafile.xlsx) returned HTTP 403 from the download environment. A [pinned public copy of the publication](https://github.com/rbillyjames0221/psgc-api/blob/983285a08dc9929c65f020dd59f632818cd91333/seed/PSGC-3Q-2026-Publication-Datafile.xlsx) supplied the actual workbook. The copy's hash was checked against a second retrieval from the same repository. It is a reproducibility check, not a PSA digital signature. Direct byte comparison with a government download remains unverified.

- Workbook SHA-256 is `8aad47f84e4f6317dc4222b9fe35d36b5d71f2b74ad8f0c7622289c131dc9a59`.
- [Bundled JSON](../data/psgc/2026-Q3.json) SHA-256 is `e7bdaa9c886e2b4ca17fa2639a7c1d3f682e086776894dacffdafb31ab5dd313` with LF line endings.
- All 1,742 in-scope workbook code/name pairs matched after trimming whitespace and removing Lucena's footnote marker. The totals for every region matched the workbook's National Summary sheet. The official national figures agree, including 33 highly urbanized cities (HUC), 5 independent component cities (ICC) and 111 component cities (CC). No in-scope omissions were identified relative to that release. Barangays and Manila submunicipal districts are excluded.

## How a selection works

Think of a code as a stable lookup key within this release. Two places named Carmen can have different codes. When someone selects Urdaneta City, the application looks up its parent province Pangasinan and its region Ilocos. The parent choices must agree with that path. A leading zero is significant. Codes are strings, and the service resolves nine-digit values only through the workbook's explicit correspondence field. It never converts an old identifier by inserting zeros.

```mermaid
flowchart TD
    A[Reviewed PSA workbook] --> B[Validate workbook and compile locations]
    B --> C[Checked local JSON]
    C --> D[Flask directory and lookup indexes]
    D --> E[Browse, Manage and Apply]
    E --> F[Check codes and parent relationships]
    F --> G[Filter coverage or save a program]
    F --> H[Save application residence]
    H --> I[Score against separate target province]
```

The interface uses city labels such as Urdaneta City for PSA names such as City of Urdaneta. A parent change clears dependent selections. Towns and provinces are sorted by the displayed label. NCR skips the province control. In mixed regions, choose **No province** for direct regional locations, then choose the town. Until a town is picked, the browse results cover that entire region.

The app puts all HUCs and ICCs directly under the region for coverage. This includes Dagupan even though its statistical identifier contains a Pangasinan prefix. Other direct locations include Pateros, Isabela City in Region IX and the eight BARMM Special Geographic Area municipalities. These 48 entries have a null directory province. The two non-province area headers in the workbook are excluded from the province list. The approach uses PSA's statistical treatment of Lucena as an HUC and makes no separate legal determination.

| Selected scope | Included programs |
|---|---|
| All locations | Every coverage type, including unspecified and unresolved legacy records |
| Nationwide only | Explicitly nationwide programs |
| Region | Province-wide and city or municipal programs within the region, plus nationwide |
| Province | Province-wide programs, dependent localities within that province and nationwide |
| City or municipality | Exact locality, its actual province-wide coverage when applicable, and nationwide |

Search, funding and availability narrow those results independently. Unspecified and unresolved entries have no verified geographic match. There is no region-wide scholarship type or new geographic eligibility requirement.

## API and storage

| Surface | Contract |
|---|---|
| `GET /api/psgc/directory` | Public. Returns `release`, `as_of`, `published`, `source`, `counts` and `places`. Each record has `code`, `legacy_code`, `name`, `kind` and applicable `region_code`, `province_code`, `city_class`. A matching ETag returns 304. Invalid local data returns 503. |
| `GET /api/psgc/provinces` | Existing authenticated endpoint returning 82 sorted names from the same snapshot. |
| `GET /api/scholarships` | Supports `region_code`, `province_code`, `locality_code`, `q`, `status` and `funding_type`. Use `coverage=nationwide` alone for geographic scope. The deepest code determines the path. Conflicting parents return 400. |
| `POST /api/scholarships` and `PUT /api/scholarships/:id` | Coordinator only. Existing `coverage` enum plus relevant code path or `coverage_code`. GET responses include saved names, `coverage_code` and derived `coverage_region`. |
| `POST /api/applications` and `PUT /api/applications/:id` | Applicant only. New applications still require email verification. Supply a locality and any applicable parents. The API stores the locality code and derives the name fields. A pending application can be corrected. |

For example, append these fields to an existing municipal scholarship creation payload.

```json
{
  "coverage": "municipality",
  "region_code": "0100000000",
  "province_code": "0105500000",
  "locality_code": "0105546000"
}
```

Pateros uses `region_code=1300000000` and `locality_code=1381701000` with no province. Selecting a code verifies that the location exists. It provides no proof that the applicant lives there.

**Schema 7** adds nullable TEXT fields `scholarships.coverage_code` and `applications.locality_code`. Parent codes are derived from the directory. An empty province string represents a confirmed locality without a province in the original non-null column. Matching older records uses whitespace and case normalization, exact province relationships and explicit City of / City aliases. Contradictory or ambiguous values keep their names and a null code. Previous acknowledgments retain their original version. The privacy draft for new registrations changed to `draft-2026-12-16` to describe location storage.

**Correcting old records.** Coordinators can edit a scholarship and select its verified location or keep the saved text using `keep_coverage`. Applicants can keep a pending location with `keep_location` or choose the correct path. Both flags only reuse an existing unresolved value. For paper imports, authorized coordinators should check evidence, back up the data and review a corrected source row before reimporting it under the same program and student number. An import can replace the row's other inputs. Screened online records remain locked. Escalate those corrections to the institution's authorized records process. No additional editing authority was granted.

The five stages retain their order, eligibility, ranking, tie-breaking and weights. Acquire carries the optional code, Validate checks coded places, Clean retains existing name normalization, Process still uses the applicant's province for the 15% residency criterion, and Store persists the code. Old CSVs with name fields remain usable. Include a string `locality_code` for a province-free entry and leave province empty. A conflicting code and name pair is rejected. Existing ranking export columns are unchanged. GWA remains 50%, income 35%, and essay inputs carry no weight.

## Availability and updating

The application loads the checked-in directory once per process, builds code and name indexes and serves it from Flask. The browser can cache it for 24 hours. No applicant data is sent to any geographic service. A provider outage has no effect on the three forms. The application server and its valid local file are still required. A missing or corrupt file is an operational error and must be restored from the reviewed release.

For maintenance only, run `python -m scripts.refresh_psgc` to reproduce the pinned release. This command tries PSA and then the pinned mirror, using five-second connect and twenty-second read timeouts. It verifies the workbook before parsing, checks counts and relationships, checks the output hash and replaces the directory atomically. Failed, partial and unrecognized downloads leave the existing file intact. There is no unattended adoption of a later quarter.

For a new release, review the PSA update and changes to code mappings. Update the source URLs, dates, hashes, counts, exceptions and tests in a review branch. Compare all earlier identifiers before replacing the snapshot. A stored code that has changed needs an explicit, reviewed migration. Restart application processes and account for the browser cache when deploying an approved change.

## Verification and manual walkthrough

**User-confirmed walkthrough.** The team passed the cascading region, province, city and municipality filters, including NCR and independent cities. Clearing filters, setting program coverage during coordinator creation and choosing an applicant residence also passed. These observations are separate from the earlier automated checks below.

| Check | Observed result |
|---|---|
| Baseline at `e578513` | 164 passed in 73.184 seconds |
| Geographic tests | 12 passed, including invalid hierarchies, duplicate names, residency scoring and populated version 6 upgrade |
| Revision 1.1 `python -m unittest discover -s tests -v` | 176 passed in 76.622 seconds, zero failures, errors or skips on Python 3.14.7. See the [latest regression run](revision-test-results.txt) for subsequent revisions. |
| `python -m tests.geography_browser` | Headless Chrome passed at 390 and 1344 CSS pixels on temporary localhost databases. Both widths checked overflow, option ordering, combined filters, empty state, reset, nationwide, coordinator edit restoration and applicant submission and reopening. |
| Database preservation | Fresh initialization and repeated upgrades from synthetic v2 and populated v6 fixtures passed. Compared original columns in eight tables and checked SQLite integrity and foreign keys. |

### Steps to repeat or extend the walkthrough

Use the [isolated local setup](post-presentation-revisions.md#safe-local-walkthrough) and fictional accounts from README section 12. Chrome checks require an installed Chrome or Chromium executable. If it is outside the default locations, set `CHROME_PATH`.

1. Open Browse Scholarships signed out. Check for all 18 regions plus All locations and Nationwide only. Choose Ilocos Region → Pangasinan → Urdaneta City. The untouched demo shows ten matching programs including five nationwide.
2. Choose Public, Available and search for Merit. Expect one result. Change the province to La Union. Check that the city clears and the empty message appears. Clear filters should restore 20 programs. Nationwide only should show five.
3. Choose NCR. Confirm that the province field is skipped and both Quezon City and Pateros are available. Choose CAR → No province → Baguio City. Confirm that a location without a local grant remains selectable.
4. Sign in as coordinator01. Create an open private city scholarship for Baguio. Save it, reopen it and verify the region and city. Change coverage to Urdaneta City, save and check that it appears under Pangasinan. Leave the residency scoring target unchanged.
5. Sign in as the freshly seeded applicant01. Choose an available program, enter fictional details, select NCR → Pateros and save. Reopen the pending record and verify that no province has been assigned. Upload sample evidence to test screening.
6. Run the pipeline as coordinator and inspect the ranking as committee. Check that an applicant in Pateros earns zero Pangasinan residency points while a matching Pangasinan applicant earns 15. Test the same choices at a narrow viewport.
7. For offline checks, keep localhost accessible and disconnect external internet access. Reload the three pages and repeat a selection. Run `python -m unittest tests.test_services tests.test_geography -v` for mocked timeout, malformed response, cache and migration checks.

The geographic browser checks ran against temporary databases at simulated viewport sizes. Physical device and Render testing remain separate. The team confirmed actual verification and approval messages in Gmail during the [controlled local email walkthrough](post-presentation-revisions.md#completed-manual-checks). No production deployment is claimed.

## Files and commits

Paths are relative to the repository root. The branch is `feature/post-presentation-revisions`.

| Change | Files |
|---|---|
| `19eae24` directory and refresh | Added `data/psgc/2026-Q3.json` and `scripts/refresh_psgc.py`. Updated `config.py`, `routes/application_routes.py`, `services/psgc.py`, `tests/helpers.py` and `tests/test_services.py`. |
| `1b7adb5` selections and migration | Added `static/js/geography.js` and `templates/_geography.html`. Updated `app.py`, `config.py`, `db.py`, `models/scholarship.py`, `pipeline/{acquire,exceptions,store,validate}.py`, `routes/{application_routes,scholarship_routes}.py`, `scripts/seed.py`, `services/psgc.py`, `static/css/style.css`, `static/js/app.js`, `templates/{apply,manage-scholarships,privacy,scholarships}.html` and `tests/test_coverage.py`. Only new demo data uses the corrected sample place pairs. |
| `37f7cad` regression coverage | Added `tests/test_geography.py`, `tests/geography_browser.py` and `tests/geography_browser.html`. |
| Documentation | Added this report and `docs/psgc-provider-comparison.csv`. Updated `README.md`, `templates/architecture.html`, `templates/compare.html`, `docs/architecture.html`, `docs/ai-slop-guide.md`, `docs/pipeline.md`, `docs/post-presentation-revisions.md` and `docs/revision-test-results.txt`. |

Review with `git log --oneline e578513..HEAD` and `git diff --stat e578513...HEAD`. No merge, push, deployment or production configuration change was performed.
