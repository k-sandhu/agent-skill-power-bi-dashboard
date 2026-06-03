# Model And Report Rules

Use these rules when authoring TMDL semantic models, Power Query M, DAX, and PBIR report files.

## Contents

- Direct Authoring
- Data Source And Power Query
- Model Symbol Table
- Model Defaults
- Desktop-Compatible TMDL Subset
- Date Table
- DAX Rules
- Slicer Rules
- Chart Rules
- Report UX And Interaction Rules
- Performance Rules
- Report Authoring Rules
- PBIR Folder Rules
- PBIR-Legacy Compatibility Rules
- Anti-Patterns

## Direct Authoring

- Treat PBIP, TMDL, PBIR, Power Query M, manifest, and validation files as source files.
- Edit existing artifacts in the smallest safe scope.
- Preserve unknown-but-valid files.
- Use scripts only for deterministic linting, schema validation, data profiling, or sample data creation.
- When a file format is documented by Microsoft, follow the official schema and docs listed in `microsoft-docs.md`.

## Data Source And Power Query

Ask for source mode unless the user has already specified it:

- `mock_data`: create deterministic local sample files and load them through Power Query M.
- `local_file`: use `File.Contents("<path>")` plus parser.
- `local_folder`: use `Folder.Files("<path>")`.
- `web_api`: use `Web.Contents("<base-url>", [RelativePath = "...", Query = [...]])`.
- `database_or_connector`: use the appropriate connector expression, but never embed credentials.
- `existing_project`: preserve and modify the existing source expressions unless the user asks to change them.

For demo dashboards, prefer build-time extracts into local CSV/JSON/Excel files unless the user explicitly requests live web/API refresh. Runtime web queries make Desktop validation, credentials, privacy prompts, and reproducibility harder; document the tradeoff when live refresh is intentional.

Preferred M patterns:

```powerquery
let
    Source = Csv.Document(
        File.Contents("C:\path\file.csv"),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Promoted
```

```powerquery
let
    Source = Excel.Workbook(File.Contents("C:\path\file.xlsx"), null, true),
    Sheet = Source{[Item = "Sheet1", Kind = "Sheet"]}[Data],
    Promoted = Table.PromoteHeaders(Sheet, [PromoteAllScalars = true])
in
    Promoted
```

```powerquery
let
    Source = Json.Document(
        Web.Contents(
            "https://api.example.com",
            [RelativePath = "v1/items", Query = [limit = "1000"]]
        )
    )
in
    Source
```

For API keys, use `ApiKeyName` for the parameter name only. Credential values belong in Power BI credential storage, not in files.

For multiple-source queries, document expected privacy levels and avoid merges that require data to cross private/organizational/public boundaries. Do not depend on "ignore privacy levels" because that setting is not honored for published semantic models.

Generated M safety rules:

- Do not use double row selectors such as `Column{{0}}` or `Table{{0}}`; use a single row selector like `Source{0}` only when that is the intended shape.
- Keep `Table.SelectColumns`, `Table.TransformColumnTypes`, and `Table.ExpandTableColumn` calls mechanically simple and lintable.
- Use a nested list of `{columnName, type}` pairs for `Table.TransformColumnTypes`.
- Use list arguments for expanded and replacement column names in `Table.ExpandTableColumn`.
- Prefer explicit intermediate names over dense inline expressions when it improves parseability.

## Model Symbol Table

After TMDL validation, construct a symbol table. Include:

- tables, columns, measures, hierarchies, relationships
- hidden flags, key flags, display folders, data categories, summarize-by settings
- calculation groups and calculation items
- field parameters
- perspectives, if used

Prefer a symbol table from TOM/TMDL tooling. If unavailable, build a static symbol table from TMDL text and mark it as static in validation output.

## Model Defaults

Apply unless the user overrides:

- `culture`: `en-US`
- `defaultPowerBIDataSourceVersion`: `powerBI_V3`
- `discourageImplicitMeasures`: `true`
- `timeIntelligenceEnabled`: `false`

## Desktop-Compatible TMDL Subset

When the target is local Power BI Desktop, emit the smallest TMDL surface that Desktop has accepted or that a TOM/TMDL loader has validated.

Do not emit these properties in incompatible contexts:

- `cardinality:` inside `relationships.tmdl`
- `contentType:` inside culture files
- Direct table-level `description:` or other descriptive metadata unless loader validation accepts it

Keep rich business descriptions, synonyms, and authoring notes in the manifest or supported metadata when Desktop rejects direct TMDL metadata.

Do not externally mutate automatic date tables. If creating datetime columns outside Desktop, create and mark an explicit date table because Desktop does not automatically generate local date tables from external edits.

For composite models, Direct Lake models, or synced objects, preserve required Power BI synchronization markers such as `changedProperties` and `PBI_RemovedChildren` when intentionally customizing or removing synced metadata. Prefer Desktop/Fabric-generated baselines for these model types.

Named expressions and query groups:

- Use root-level `expressions.tmdl` only when shared/named Power Query expressions are needed.
- If an expression or partition includes `queryGroup: <name>`, also emit a matching root-level `queryGroup <name>` object. Power BI Desktop May 2026 rejects a project when `expression DataFolder` or similar references a missing query group.
- Omit `queryGroup:` properties entirely for simple generated reports unless a Desktop/Fabric-created baseline already uses query groups.

Numeric columns:

- Set `summarizeBy` to `none` unless intentionally aggregatable.
- Set `formatString` to a semantic type where possible.
- Never use divide-by-millions format string tricks such as `,,` or `,,,`.

Keys:

- Primary dimension keys: hidden, `isKey: true`, `int64` unless source requires another stable type.
- Fact foreign keys: hidden, `int64` unless the related dimension key uses another type.
- Fact row-level surrogate keys should not be imported unless documented for traceability and hidden.

Dates and geography:

- Date columns use `date` unless time is meaningful.
- Canonical date dimension column has `dataCategory: Time`.
- Geography columns use semantic categories such as `Country`, `State or Province`, `City`, `Continent`, `Postal Code`, `Latitude`, or `Longitude`.

User-facing business measures:

- Set explicit format string.
- Set display folder to one of `1. Headline`, `2. Performance`, `3. Risk`, `4. Operations`, `9. Diagnostics`.
- Add a one-sentence business definition in supported metadata or manifest.
- Add at least one synonym in supported metadata or manifest.

## Date Table

Build one reusable date dimension. Required columns:

- `Date`, `Year`, `Quarter`, `MonthNum`, `MonthName`, `YearMonth`, `YearQuarter`
- `DayOfWeek`, `DayName`
- `IsBusinessDay`, `IsMonthEnd`, `IsQuarterEnd`, `IsYearEnd`
- `IsCurrentMonth`, `IsCurrentYear`, `IsPriorYear`

If fiscal year differs from calendar year, also include:

- `FiscalYear`, `FiscalQuarter`, `FiscalMonthNum`, `FiscalYearMonth`, `FiscalYearMonthSort`

Sort-by:

- `MonthName` sorted by `MonthNum`
- `DayName` sorted by `DayOfWeek`
- Fiscal quarter/month sorted by fiscal sort columns when fiscal fields exist

Hierarchies:

- Calendar: `Year > Quarter > Month > Date`
- Fiscal: `FiscalYear > FiscalQuarter > FiscalMonth > Date`, when fiscal

Date range:

- Drive from min/max across all fact date columns using Power Query or source profiling.
- Buffer by plus/minus 90 days unless the user specifies otherwise.
- Never hardcode the date range unless explicitly requested or using deterministic mock data.
- Mark the table as a date table.

## DAX Rules

Every non-diagnostic measure should:

- Have a business definition, display folder, and explicit format string.
- For generated Desktop-targeted TMDL, keep the DAX expression on the same `measure <name> = <expression>` line unless a real serializer or Desktop-generated fixture proves a richer multi-line expression is accepted.
- Use a name that does not match any column name in the model. Prefer descriptive names such as `Value A Total` over `ValueA` when an imported `ValueA` column exists, and update DAX dependencies plus report visual `queryRef` values after any rename.
- Avoid unnecessary iterator functions over large fact tables.
- Avoid hardcoded business constants unless documented.

Percentage/rate measures:

- Return decimal values such as `0.055` for 5.5%.
- Use percentage formatting for display.
- Do not divide by 100 in DAX to compensate for poorly scaled source data.

Currency measures:

- Declare whether values are source currency, reporting currency, or converted currency.
- Do not mix currencies without an explicit FX model.

Date intelligence:

- Use the marked date table.
- Do not depend on auto date/time.

## Slicer Rules

Choose slicer mode from data shape:

- Date range use case: `Between`
- Last 7/30/90 days UX: `RelativeDate`
- Numeric continuous: `Between`
- Boolean: `Tile`
- Categorical distinct count <= 7: `Tile`
- Categorical distinct count <= 15: `List`
- Categorical distinct count > 15: `Dropdown`
- Hierarchy field: `List` with stacked fields and expandable hierarchy

Never default every slicer to a vertical list.

## Chart Rules

Choose visual type from data shape:

- Time series with <= 7 series: `lineChart`
- Time series with > 7 series: line chart with selector/small multiples, or ranking visual
- Composition over time: stacked area variants when supported by schema/template
- Few categories <= 5: pie/donut only for clear part-to-whole comparisons
- Many categories 6-15: clustered bar sorted by value
- Many categories > 15: top-N bar with `Other` bucket
- Hierarchy with size: treemap when supported
- Discrete change steps: waterfall when supported
- Two-measure correlation: scatter when supported
- Single value versus target: KPI/card when supported
- Tabular comparison: table/matrix with conditional formatting when supported

Never use a raw gauge for executive contexts unless specifically requested.

## Report UX And Interaction Rules

Start report authoring from the user's decision workflow:

- Overview pages answer "what changed, where, and whether action is needed."
- Detail pages answer "why did it change and which records/categories are driving it."
- Drillthrough pages answer a specific entity question and must declare required drillthrough fields.
- Tooltip pages add context without becoming the only place a critical metric is available.
- Exception/risk pages prioritize outliers, threshold breaches, missing data, and operational follow-up.

Interaction rules:

- Define slicer scope per page and across pages before authoring visuals.
- Keep cross-filter and cross-highlight behavior intentional. Disable interactions that make a visual misleading or unreadable.
- Use sync slicers only when cross-page state improves the workflow; document sync groups.
- Bookmarks and buttons must have named targets and a reset path when they change filters, visibility, or navigation.
- Drillthrough and tooltip page bindings must reference fields that exist in the semantic model and visuals that still exist after copying.
- Avoid hiding critical state in bookmarks, slicer selections, or visual-level filters without documenting it in the manifest.
- Use dynamic titles/subtitles when slicers materially change the interpretation of a page.

Theme and formatting rules:

- Use a real theme for branded or production-like reports: data colors, background, foreground/text, visual headers, grid/table styling, and high-contrast implications.
- Conditional formatting must encode a documented business rule, threshold, variance, or status. Record hardcoded thresholds in the manifest.
- Avoid decorative-only visuals unless they clarify grouping, navigation, or status.
- Use consistent number/date formats across visuals and model measures. Prefer ISO dates in validation and manifest outputs.

Mobile:

- Create or edit mobile layout only from an existing Desktop-generated mobile baseline or a proven fixture.
- If mobile layout cannot be authored safely, mark mobile validation `NOT RUN` and ensure the default report canvas remains usable at common desktop/browser sizes.

## Performance Rules

Design for model and report performance before validation:

- Prefer import mode and star schema for generated dashboards unless DirectQuery, Direct Lake, or composite mode is explicitly required.
- Keep page visual count low enough for repeated use; split dense workflows into overview/detail pages instead of one overloaded canvas.
- Avoid high-cardinality columns in slicers, legends, and visible tables unless the use case requires them and the manifest documents the risk.
- Use explicit measures and pre-shaped dimensions instead of heavy visual-level calculations or repeated implicit aggregations.
- Avoid many-to-many, bidirectional, and limited relationships unless the model requirement is explicit and the tradeoff is documented.
- For DirectQuery/composite scenarios, document source query folding expectations, native query prompts, aggregation strategy, and gateway/capacity implications.
- Treat performance validation as `NOT RUN` unless actual timing, Performance Analyzer export, XMLA diagnostics, or equivalent tooling is executed.

## Report Authoring Rules

Choose report storage before editing visuals:

- PBIR folder format: preferred for externally editable reports when an existing Desktop/Fabric-created PBIR project or template exists.
- PBIR-Legacy: compatibility path only; use for existing legacy reports, repair, or explicit draft work.

Common rules:

- Compute visual positions from a grid.
- Define page role, interaction behavior, and performance budget before placing visuals.
- Add alt text to every data visual when the format can represent it reliably.
- Set explicit tab order per page.
- Set sync-slicer groups for cross-page filters when appropriate.
- Preserve unknown-but-valid report files when editing projects.

## PBIR Folder Rules

Expected structure:

```text
<project>.Report/
  definition.pbir
  definition/
    report.json
    version.json
    pages/
      pages.json
      <page_name>/
        page.json
        visuals/
          <visual_id>/
            visual.json
            mobile.json
```

Requirements:

- `definition.pbir` uses version `4.0+`.
- Load exact schemas declared by generated or modified files.
- Keep schema-typed report metadata exact. If `definition/report.json` contains `reportVersionAtImport`, follow the declared report schema: older report schema examples use a string such as `"5.55"`, while newer report schema examples can use an object with `visual`, `report`, and `page`.
- Write one file per page and visual per PBIR convention.
- Ensure page names in `pages.json` exactly match page folders and `page.json.name`.
- Ensure visual folder names exactly match `visual.json.name`.
- Use only PBIR-compliant page and visual folder names: letters, digits, underscores, and hyphens.
- Preserve existing object names when editing Desktop/Fabric-created reports; do not normalize old names for aesthetics because existing references may depend on them.
- Ensure copied pages have unique `pageBinding.name` values and copied bookmarks only reference pages and visuals that also exist in the target report.
- Treat `pages.json.activePageName` as a real page reference; an invalid value may be auto-fixed by Desktop and then saved over the authored metadata.
- Use Desktop/Fabric-generated object names and examples when possible.
- For Desktop-rendered work, start from a Desktop/Fabric-created PBIR baseline when possible. Directly authored PBIR folder reports remain draft for Desktop rendering until open validation proves pages and visuals render.
- Do not claim Desktop render compatibility until Desktop/Fabric/open validation passes. Power BI Desktop May 2026 has been observed failing to hydrate at least one directly authored PBIR folder report and looking for legacy `visualContainers`.
- Avoid custom visuals unless the user requests them and the package/source is known. If `publicCustomVisuals` is used, include matching assets and document tenant/licensing/governance risk.

## PBIR-Legacy Compatibility Rules

Expected structure:

```text
<project>.Report/
  definition.pbir
  report.json
```

Requirements:

- `definition.pbir` uses version `1.0`.
- `report.json` has top-level `config`, `layoutOptimization`, `resourcePackages`, and `sections`.
- Top-level `config` is stringified JSON with `version`, `activeSectionIndex`, and Desktop-compatible theme metadata for Desktop-targeted work.
- `sections[]` contains `name`, `displayName`, `displayOption`, `width`, `height`, `filters`, `config`, and `visualContainers`.
- Every visual container has `x`, `y`, `z`, `width`, `height`, `filters`, and stringified JSON `config`.
- Every visual config parses to JSON with `name`, `layouts`, and `singleVisual`.
- `singleVisual` includes `visualType`, `projections`, and `prototypeQuery` for data visuals.
- Use native visual type strings from Desktop-generated examples, known-good fixtures, or documented working builds.

## Anti-Patterns

Avoid:

- Treating helper scripts as the dashboard definition.
- Creating PBIR folder reports from scratch and claiming Desktop render compatibility without a Desktop/Fabric baseline and render validation.
- Treating PBIR schema validation as evidence that Power BI Desktop will hydrate pages or visuals.
- Serializing schema-constrained report fields from memory instead of validating their exact type, such as writing `reportVersionAtImport` as an object.
- Creating a measure with the same name as an imported or calculated column.
- Emitting multi-line generated measure expressions that Desktop may deserialize as DAX plus TMDL metadata lines.
- Leaving live measure expressions polluted with `formatString:`, `displayFolder:`, `description:`, or `SYNTAXERROR`.
- Renaming PBIR page or visual folders without updating every matching JSON `name` field and reference.
- Copying PBIR pages, visuals, bookmarks, drillthrough, or tooltip metadata without checking page/visual references and `pageBinding.name` uniqueness.
- Treating `activePageName` auto-repair by Desktop as a clean validation pass.
- Leaving `.pbi/cache.abf`, `.pbi/localSettings.json`, or stale `.pbi/unappliedChanges.json` in a packaged artifact.
- Emitting `queryGroup:` on expressions or partitions without declaring the referenced `queryGroup` object.
- Relying on automatic date/time generated tables or external edits to automatic date tables.
- Ignoring Fabric Git `.platform` logical IDs, path limits, file-size limits, or system-file mode.
- Adding auxiliary notes, validation files, or scripts inside Fabric item folders that Fabric Commit to Git may delete.
- Editing unsupported project files outside Desktop, such as legacy `report.json`, without a compatibility warning.
- Format strings that scale values with `,,` or `,,,`.
- Snowflaked dimensions when denormalized dimensions are better for VertiPaq and usability.
- Visible row-level surrogate primary keys on fact tables.
- Hardcoded visual positions instead of grid-derived positions.
- Cross-join sample data that creates implausible combinations.
- Storing percentages as 5.5 for 5.5%; store `0.055` and format as percent.
- Default vertical-list slicers for every field.
- Guessed visual type names.
- Leaving implicit measures or auto date/time enabled.
- Claiming success without self-verification.
- Rewriting entire artifacts for small existing-project edits.
