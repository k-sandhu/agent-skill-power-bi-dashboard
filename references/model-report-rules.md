# Model And Report Rules

Read this when modeling beyond the template's patterns or choosing visuals and
interactions for a non-trivial report.

## Contents

- Power Query Source Patterns
- Generated M Safety
- Model Defaults
- Desktop-Compatible TMDL Subset
- Date Table
- DAX Rules
- Slicer Selection
- Chart Selection
- Report UX Rules
- Performance Rules
- Anti-Patterns

## Power Query Source Patterns

Embed the chosen source in each table's partition M. Never embed credential values;
`ApiKeyName` carries a key *name* only.

```powerquery
// Local CSV (the template's pattern)
let
    Source = Csv.Document(File.Contents("C:\path\file.csv"),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Promoted

// Excel
let
    Source = Excel.Workbook(File.Contents("C:\path\file.xlsx"), null, true),
    Sheet = Source{[Item = "Sheet1", Kind = "Sheet"]}[Data],
    Promoted = Table.PromoteHeaders(Sheet, [PromoteAllScalars = true])
in
    Promoted

// Web API
let
    Source = Json.Document(Web.Contents("https://api.example.com",
        [RelativePath = "v1/items", Query = [limit = "1000"]]))
in
    Source
```

`Folder.Files("<path>")` for folders; connector functions for databases. For demo
dashboards, extract web/API data at build time into `data/generated/` and load the
local files — live refresh only when explicitly requested (credentials, privacy
prompts, and reproducibility all get harder). For multi-source queries, avoid merges
that cross private/organizational/public privacy boundaries; "ignore privacy levels"
is not honored for published semantic models.

## Generated M Safety

The linter enforces these because each one has produced a Desktop `M Engine error`:

- Single row selectors only: `Source{0}`, never `Column{{0}}` / `Table{{0}}`.
- `Table.TransformColumnTypes` takes a nested list of `{columnName, type}` pairs.
- `Table.ExpandTableColumn` takes list arguments for expanded (and replacement) names.
- Balanced delimiters, no empty top-level arguments, explicit intermediate step names.

Static M lint is not refresh proof — only Desktop/TOM refresh proves import works.

## Model Defaults

Apply unless the user overrides (the template already does):

- `culture: en-US`, `defaultPowerBIDataSourceVersion: powerBI_V3`
- `discourageImplicitMeasures` (explicit measures only in visuals)
- Auto date/time off (`annotation __PBI_TimeIntelligenceEnabled = 0`) with an
  explicit, marked Date table.

## Desktop-Compatible TMDL Subset

Emit the conservative subset the template uses — tabs for indentation, and:

- Never `cardinality:` on relationships, `contentType:` in cultures, or table-level
  `description:` — Desktop rejects each as an unsupported property.
- Measures: single-line DAX after `measure <name> =`, with `formatString:`.
  Multi-line expressions can deserialize with TMDL metadata lines polluting the DAX
  (symptom: live expression contains `formatString:` or `SYNTAXERROR`).
- `queryGroup:` references require a matching declared `queryGroup` object; for
  simple projects, omit query groups entirely.
- Keys: dimension keys `isKey` + hidden; fact foreign keys hidden; no visible
  row-level surrogate keys on facts.
- Numeric columns: `summarizeBy: none` unless intentionally aggregatable; semantic
  `formatString`; never scale-by-comma tricks (`#,0,,`).
- Geography columns get `dataCategory` (`Country`, `City`, `Latitude`, ...).
- model.tmdl must `ref table` every table file; tables/columns need `sourceColumn`.
- For composite/Direct Lake/synced models, preserve `changedProperties` and
  `PBI_RemovedChildren` markers; prefer Desktop/Fabric-generated baselines.

## Date Table

One reusable date dimension (template ships a CSV-backed one), marked as the date
table (`dataCategory: Time` on the table, `isKey` on the Date column). Columns:
`Date, Year, Quarter, MonthNum, MonthName, YearMonth, DayOfWeek, DayName`, plus
`IsBusinessDay`/month-end flags and fiscal columns when the calendar needs them.
Sort `MonthName` by `MonthNum`, `DayName` by `DayOfWeek`. Drive the range from
min/max across fact dates with ~90 days buffer; regenerate the CSV rather than
hardcoding a stale range. Every fact date must fall inside the Date table range.

## DAX Rules

- Measure names must not collide with any column name (model load failure) and
  should be descriptive: `Total Revenue`, not `Revenue` when a Revenue column exists.
- Every user-facing measure: explicit `formatString`; keep business definitions in
  the manifest.
- Percentages return decimals (`0.055` for 5.5%) and format as percent — never
  divide by 100 to compensate.
- Currency measures state their currency basis; no mixed currencies without an FX
  model.
- Time intelligence uses the marked Date table, never auto date/time.
- `DIVIDE(a, b)` over `a / b` for safe division; avoid iterators over large facts
  when a simple aggregate works.

## Slicer Selection

Choose mode from data shape (set via `objects.data.mode`, see visual-snippets.md):

| Data shape | Mode |
|---|---|
| Date range | `Between` |
| Last N days UX | `RelativeDate` |
| Numeric continuous | `Between` |
| Boolean or <= 7 categories | Tile |
| 8-15 categories | List |
| > 15 categories | `Dropdown` |

Never default every slicer to a vertical list.

## Chart Selection

| Data shape | Visual |
|---|---|
| Time series, <= 7 series | `lineChart` |
| Time series, more series | line with selector, or ranked bar |
| Single value / KPI | `card` (target comparison: `kpi`) |
| <= 5 categories, part-to-whole | `pieChart`/`donutChart` (only genuinely part-to-whole) |
| 6-15 categories | `clusteredBarChart` sorted by value |
| > 15 categories | top-N bar with Other bucket |
| Two-measure correlation | `scatterChart` |
| Discrete change steps | `waterfallChart` |
| Detail comparison | `tableEx` / `pivotTable` |

No gauges for executive contexts unless requested.

## Report UX Rules

- Page roles drive layout: overview answers "what changed, do I need to act";
  detail answers "why"; drillthrough answers one entity's question; tooltip pages
  add context. Default builds: overview first, detail when implied.
- Keep cross-filter behavior intentional; disable interactions that make a visual
  misleading. Bookmarks/buttons need named targets and a reset path.
- Every page: a title visual, explicit ascending tab order, no overlapping boxes.
- Conditional formatting only encodes documented thresholds; record them in the
  manifest.
- Consistent number/date formats across visuals and measures.
- Mobile layouts only from a Desktop-generated baseline; otherwise note mobile as
  not validated.

## Performance Rules

- Import mode + star schema unless DirectQuery/composite is explicitly required.
- Keep pages under ~12 visible visuals; split dense workflows into pages.
- Keep high-cardinality columns out of slicers, legends, and visible tables unless
  required and documented.
- Avoid many-to-many and bidirectional relationships unless explicit and documented.
- Performance is `NOT RUN` unless actual timings were captured (Performance
  Analyzer, DAX Studio, XMLA diagnostics) — visual counts and BPA checks are risk
  signals, not measurements.

## Anti-Patterns

Each of these has caused a concrete failure:

- Authoring report/TMDL shapes from memory instead of template/snippets/CLI.
- Treating schema validation as Desktop render proof.
- Measure named after a column; multi-line generated measure DAX.
- Renaming PBIR folders without updating matching JSON `name` fields.
- Copying pages/bookmarks without unique `pageBinding.name` and valid references.
- `queryGroup:` without a declared group object.
- Hardcoded visual positions instead of grid-derived ones; overlapping boxes.
- Cross-join mock data (implausible combinations); percentages stored as `5.5`.
- Packaging `.pbi/cache.abf` or `.pbi/localSettings.json`.
- Rewriting whole artifacts for small edits; normalizing Desktop-generated names.
