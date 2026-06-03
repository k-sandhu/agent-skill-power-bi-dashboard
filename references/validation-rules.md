# Validation Rules

Validation integrity determines the status label. Prefer explicit `NOT RUN` over implied success.

## Contents

- Required Tooling
- Power BI Lint
- Report Storage Validation
- PBIR Schema Validation
- PBIR Folder Structural Validation
- PBIR-Legacy Structural Validation
- TMDL Validation
- Power Query M Validation
- DAX Validation
- Visual Reference Validation
- Referential Integrity
- BPA Rules
- Privacy Rules
- Layout And Accessibility Validation
- Interaction Validation
- Performance Validation
- Power BI Desktop Error Triage
- Self-Verification Table

## Required Tooling

Before finalizing, detect and report:

- Power BI lint script: `scripts/powerbi_lint.py`.
- PBIR JSON schema validator: `ajv`, `jsonschema`, or equivalent.
- Ability to load or fetch the exact `$schema` URL declared in each PBIR JSON file.
- TMDL parser/loader: Microsoft.AnalysisServices.Tabular `TmdlSerializer`, Tabular Editor CLI, TOM/AMO, XMLA/Fabric, or equivalent.
- DAX parse and dependency validator through TOM, Tabular Editor, XMLA, Power BI Desktop local model, Fabric semantic model tooling, or equivalent.
- ADOMD query capability for Desktop/Fabric row counts and live DAX smoke tests.
- TOM/AMO refresh/admin capability, including installed DLLs, Tabular Editor, or NuGet fallback package discovery for `Microsoft.AnalysisServices.retail.amd64`.
- BPA engine: Tabular Editor BPA, Fabric semantic-link BPA, or explicitly implemented static rule engine.
- Desktop/Open loader: Power BI Desktop, Fabric workspace load, XMLA endpoint, TOM loader, or equivalent.

If a required external validator is unavailable:

- Do not imply it passed.
- Mark the validation as `NOT RUN`.
- Run deterministic lint and static checks where possible.
- Cap the status according to the SKILL.md status-label rules.

## Power BI Lint

Always run the bundled lint script before reporting completion:

```bash
python scripts/powerbi_lint.py <project-or-version-root> --format json --output <validation/powerbi_lint.json>
```

The lint script must check:

- Project root contains one `.pbip` file or the supplied path is a valid PBIP project root.
- `.pbip` parses as JSON and points to an existing report folder when possible.
- Semantic model folder exists and contains `definition.pbism`.
- `definition.pbism` parses as JSON and has a supported `version`.
- TMDL semantic model folder contains `definition/database.tmdl`, `definition/model.tmdl`, `definition/relationships.tmdl`, and at least one table `.tmdl` when using TMDL.
- TMDL files do not contain known unsupported Desktop properties in unsafe contexts: relationship `cardinality:`, culture `contentType:`, or unsupported direct table-level `description:`.
- TMDL `queryGroup:` references on generated expressions or partitions resolve to a declared `queryGroup` object when query groups are emitted.
- Static Power Query M red flags: suspicious double row selectors such as `Column{{0}}`, unbalanced delimiters in generated M calls, empty top-level arguments, malformed generated calls to `Table.SelectColumns`, `Table.TransformColumnTypes`, and `Table.ExpandTableColumn`, and non-list `Table.SelectColumns` generated style warnings.
- Generated Desktop-targeted measures have a non-empty same-line DAX expression and do not include metadata tokens such as `formatString:`, `displayFolder:`, `description:`, or `SYNTAXERROR` inside the expression text.
- Static symbol table validation fails if any measure name collides with any model column name, compared case-insensitively.
- Project text files are UTF-8 without BOM; generated file paths stay below Desktop/Fabric path limits.
- `.gitignore` excludes `.pbi/localSettings.json` and `.pbi/cache.abf`; `.pbi/unappliedChanges.json` is surfaced when present.
- Report folder exists and contains `definition.pbir`.
- `definition.pbir` parses as JSON, has a supported `version`, and has a valid `datasetReference`.
- PBIR folder format, when used, has `definition/report.json`, `definition/version.json`, and `definition/pages/pages.json`.
- PBIR page and visual folders align with `pages.json`, `page.json`, and `visual.json` names.
- PBIR JSON files with `$schema` declarations parse; schema validation runs separately when a schema validator is available.
- PBIR `definition/report.json` `reportVersionAtImport` shape matches the declared report schema version.
- PBIR-Legacy `report.json`, when present, has top-level `sections[]`, `visualContainers[]`, parseable stringified visual `config`, `filters`, numeric layout fields, visual types, projections, and prototype queries.
- PBIR-Legacy top-level stringified report `config` includes `version`, `themeCollection`, `themeCollection.baseTheme`, and Desktop-compatible `resourcePackages` when targeting Desktop.
- PBIR page, visual, and pageBinding names comply with PBIR naming and uniqueness rules.
- PBIR service size limits are not exceeded: 1,000 pages, 1,000 visuals per page, 1,000 resource package files, 300 MB resource packages, and 300 MB report files.
- Fabric Git limits are not exceeded when targeting Fabric Git: 250-character paths, 25 MB files, and one system-file mode per item (`.platform` or legacy pair, not both).
- Visual query references resolve to the static symbol table where possible.
- Generated reports have at least one page and at least one visual unless explicitly model-only.
- Visual bounding boxes do not overlap within a page.
- Every visual has explicit tab order when the format exposes it.
- Drillthrough, tooltip, bookmark, button, sync slicer, and page-navigation references resolve where statically checkable.
- Privacy scan finds no secrets, tokens, passwords, private keys, credential-bearing connection strings, or unreviewed persisted PII patterns in generated artifacts. Potential PII pattern matches are warnings until confirmed real, then must be remediated or explicitly accepted by the user.
- Validation artifacts are not stale: `open_validation.json`, `dax_validation.json`, `self_verification.json`, and `BUILD_MANIFEST.md` are rewritten after later Desktop, refresh, screenshot, or DAX execution outputs.

Any lint `ERROR` blocks `VALIDATED`. Lint `WARN` items must be surfaced in the manifest and completion report.

## Report Storage Validation

Determine report storage from `<project>.Report/definition.pbir`:

- Version `1.0`: PBIR-Legacy root `report.json` is expected.
- Version `4.0+`: PBIR folder format is expected when `definition/` exists; PBIR-Legacy can still be present for compatibility but must be clearly labeled.
- Treat version `1.0` with only `definition/` PBIR folder files as a blocking storage mismatch because Desktop expects root `report.json` with `sections[].visualContainers[]`.
- Treat a report folder that contains both `definition/` and root `report.json` as mixed storage; warn and verify which files Desktop is intended to load.

For new externally edited reports, prefer PBIR folder format from a Desktop/Fabric-created template. PBIR-Legacy root `report.json` is a compatibility format and is not the preferred externally editable format.

## PBIR Schema Validation

- Validate every generated or modified PBIR JSON file against the exact `$schema` URL declared in that file.
- Do not rely on a hard-coded schema repository path.
- Cache resolved schemas into `/validation/schemas/`.
- Record schema URLs, schema versions, cache paths, and validator versions in `BUILD_MANIFEST.md`.
- If a file has no schema declaration, report it and validate structurally only when the format can be identified.
- PBIR-Legacy root `report.json` does not declare a public schema; validate it structurally instead of marking it as schema-validated.
- If PBIR `definition/report.json` includes `reportVersionAtImport`, validate against the exact declared report schema. Report schema `1.0.0` examples use a string such as `"5.55"`; report schema `3.1.0` examples use an object with `visual`, `report`, and `page`.
- Treat Python `jsonschema.RefResolver` deprecation messages as tooling warnings, not artifact failures. Prefer a current resolver such as `referencing` when updating schema validation tooling.

## PBIR Folder Structural Validation

For `<project>.Report/definition/`:

- Require `definition/version.json`, `definition/report.json`, and `definition/pages/pages.json`.
- Require every page listed in `pages.json.pageOrder` to have a matching folder and `page.json`.
- Warn when `pages.json.activePageName` is not listed in `pageOrder`; Desktop can auto-fix this and saving afterward may overwrite the authored value.
- Require every `page.json.name` to match its folder name.
- Require every visual folder to contain `visual.json`.
- Require every `visual.json.name` to match its folder name.
- Require generated page and visual names to contain only letters, digits, underscores, or hyphens.
- Require `pageBinding.name` values to be unique across copied pages, drillthrough, and page tooltip metadata.
- Validate bookmark files against existing page and visual names when bookmarks are generated or copied. Invalid copied bookmark state can be deleted by Desktop on save.
- Require at least one page and at least one visual for generated reports unless the user explicitly requested a model-only report.
- Treat directly authored PBIR as `DRAFT` for Desktop rendering until Desktop/Fabric/open validation passes.

## PBIR-Legacy Structural Validation

For root-level `<project>.Report/report.json`:

- Parse `report.json` as JSON.
- Require top-level `config`, `layoutOptimization`, `resourcePackages`, and `sections`.
- Parse top-level `config` as JSON.
- Require top-level parsed config to include `version`.
- For Desktop-targeted reports, require parsed config to include `themeCollection.baseTheme`; require `resourcePackages` to include a matching theme/shared resource entry or document why Desktop has accepted the omission.
- Require every section to include `name`, `displayName`, `width`, `height`, `filters`, `config`, and `visualContainers`.
- Require every section `visualContainers` value to be an array.
- Require every visual container to include numeric `x`, `y`, `z`, `width`, `height`, string `filters`, and string `config`.
- Parse every visual container `config` string as JSON.
- Require parsed visual config to include `name`, `layouts[0].position`, `singleVisual.visualType`, `singleVisual.projections`, and `singleVisual.prototypeQuery` for data visuals.
- Validate `prototypeQuery.From` aliases against aliases referenced by `prototypeQuery.Select`.
- Validate each projection `queryRef` against selected fields and against the static or parsed model symbol table.
- Validate page/visual layout bounds and tab order from the legacy visual container layout.

## TMDL Validation

- Validate every generated or modified TMDL file by parsing or deserializing through TMDL/TOM-capable tooling when available.
- Do not validate TMDL as JSON.
- TMDL validation must catch syntax, metadata, and serialization errors.
- Static lint must reject known unsupported emitted properties for Desktop-compatible drafts: relationship `cardinality:`, culture `contentType:`, and direct table-level `description:` unless loader support is proven.
- Static lint must reject unresolved TMDL `queryGroup:` references when generated TMDL includes named expressions or partitions assigned to query groups. This applies to direct-authored PBIP/TMDL semantic models; do not generalize it to unrelated `.pbix` generation paths.
- Verify every partition has a Power Query M expression appropriate for the selected source mode.
- Verify source paths/endpoints do not include secrets.
- Warn when `.pbi/unappliedChanges.json` exists in the semantic model folder; applying it in Desktop can overwrite externally edited Power Query expressions.
- Warn when `.pbi/cache.abf` exists in a deliverable; Desktop can load cached data and overwrite model definition metadata.

## Power Query M Validation

- Validate generated Power Query M text with the strongest available tooling. Prefer Desktop/TOM load, Power Query parser tooling, or Desktop refresh over regex-only checks.
- Static lint must reject obvious generated M syntax hazards:
  - row/index selectors shaped like `Column{{0}}` or `Table{{0}}` where a single row selector was intended
  - unbalanced parentheses, braces, brackets, or unterminated strings inside generated function calls
  - empty top-level function arguments
  - `Table.SelectColumns`, `Table.TransformColumnTypes`, and `Table.ExpandTableColumn` calls with too few arguments or list arguments missing where generated patterns require them
- Static lint should warn, not fail, when `Table.SelectColumns` uses a non-list column argument unless a real M parser or Desktop refresh proves it invalid.
- `Table.TransformColumnTypes` generated by the skill must use a nested list of `{columnName, type}` pairs.
- `Table.ExpandTableColumn` generated by the skill must pass a list for expanded column names and, when supplied, a matching list for replacement names.
- Static M lint is not proof that Power Query refresh works. Desktop/TOM refresh or an equivalent loader must still prove import refresh where available.
- Prefer local CSV/JSON/Excel extracts for generated demo dashboards unless the user explicitly requested live web/API refresh. Record when live refresh is required and what credentials/privacy prompts are expected.

## DAX Validation

Every measure must:

- Parse successfully when tooling exists.
- Resolve all dependencies.
- Avoid references to missing tables, columns, or measures.
- Avoid name collisions with any column in the model. For example, do not create both `DataTable[ValueA]` and measure `[ValueA]`; rename the measure to a descriptive label such as `[Value A Total]`.
- Write any measure/column collisions to `dax_validation.json` or BPA output before report authoring.
- Use explicit measures for report visuals, not implicit aggregations.
- For generated Desktop-targeted TMDL, serialize the DAX expression on the same line as `measure <name> =`. Multi-line measure expressions require proof from a real TMDL serializer or a Desktop-generated fixture before delivery.
- Reject live or static measure expressions that include TMDL metadata lines inside the DAX text, including `formatString:`, `displayFolder:`, `description:`, or `SYNTAXERROR`.

Where execution tooling is available, smoke-test non-diagnostic measures with a basic query such as:

```DAX
EVALUATE ROW("<MeasureName>", [MeasureName])
```

If execution tooling is unavailable, mark DAX execution smoke tests `NOT RUN`.

When Power BI Desktop/Fabric/XMLA exposes the live model, query measure metadata through DMV/TOM and persist the result. If the live expression differs materially from the authored TMDL expression, investigate before delivery.

## Visual Reference Validation

- Build a model symbol table from a parsed semantic model when possible.
- If no parser is available, build a static symbol table from direct-authored TMDL and label it as static.
- Verify every visual field reference resolves to a model column, hierarchy, field parameter, calculation item, or measure where statically possible.
- Include `queryRef`, measure names, column names, hierarchy references, calculation group references, and field parameter references.
- Planned names and design notes do not count.
- For PBIR-Legacy, inspect stringified visual container `config`, `singleVisual.projections`, `prototypeQuery.Select`, and `queryRef` values.

## Referential Integrity

- Verify all included local CSV/Excel/JSON/Parquet extracts are parseable.
- Verify all fact foreign keys resolve to related dimensions.
- Allow zero orphan foreign keys for `VALIDATED`.
- Validate fact date columns fall within the date table range.
- Write `orphan_key_report.json`, `row_counts.json`, and `date_range_report.json`.

## BPA Rules

Run a BPA-equivalent rule pass over the model. Each rule must evaluate to `PASS`, `WARN`, `FAIL`, `N/A`, or `INTENTIONAL_EXCEPTION`.

Critical rules block `VALIDATED`:

- Every measure has a format string.
- Every numeric column has `summarizeBy` explicitly set.
- Every fact-table key column is hidden.
- Date table is marked.
- No relationships have bidirectional cross-filtering without a documented exception.
- No measure references a non-existent column, table, or measure.
- No measure name collides with a column name.
- No ambiguous active relationship paths.
- No imported row-level surrogate key exists on a fact table unless documented for traceability and hidden.
- No secrets or credentials appear in model metadata, M expressions, manifests, logs, validation files, or report files.

Important rules are warnings unless strict mode is enabled:

- Every measure has a description.
- Every measure has a display folder.
- Every user-facing business measure has at least one synonym.
- Every dimension has at least one user-facing column not hidden.
- Geography columns have `dataCategory` set.
- Implicit measures are discouraged at model level.
- Auto date/time is disabled.
- No high-cardinality columns over 100k unique values are visible without explicit justification.
- No fact tables expose technical IDs to report users.
- Currency measures document currency basis.
- Percentage measures return decimal values.

## Privacy Rules

Never write the following into PBIR, TMDL, Power Query M, manifests, logs, validation outputs, or sample data:

- Secrets, access tokens, refresh tokens, passwords, private keys.
- Connection strings with embedded credentials.
- Personal identifiers not explicitly supplied for the report.
- Real PII in sample data.
- If static privacy scanning flags an email, account identifier, national identifier, or payment-card-like pattern, review whether it is synthetic, public, user-supplied, or accidental persisted data before delivery.

For source data:

- Inspect PBIR filters and slicer states for persisted data values before packaging.
- Disclose whether real values are persisted in visual metadata.
- Avoid saving slicer/filter states that expose sensitive values unless explicitly requested.
- For API keys, use Power Query `ApiKeyName` to specify key names only and rely on Power BI credentials for values.
- For multiple-source Power Query builds, document expected privacy levels and flag merges across private/organizational/public boundaries. Do not rely on "ignore privacy levels" for a published semantic model.

## Project And Fabric Rules

- Save PBIP/PBIR/TMDL/JSON project files as UTF-8 without BOM.
- Keep generated project paths short. Warn above 250 characters for Fabric Git and fail above the default 260-character Windows/Desktop limit.
- Avoid OneDrive/SharePoint as the direct Desktop save target. If a synced folder is unavoidable, document sync risk and do not treat sync success as Desktop validation.
- Do not edit unsupported preview files unless explicitly repairing them: report `.pbi/localSettings.json`, `mobileState.json`, `semanticModelDiagramLayout.json`, semantic model `diagramLayout.json`, `.pbi/cache.abf`, or `.pbi/localSettings.json`.
- Exclude `.pbi/cache.abf` and `.pbi/localSettings.json` from deliverables and source control. Surface `.pbi/unappliedChanges.json` as a risk item.
- When targeting Fabric Git, preserve `.platform.config.logicalId` for existing items; generate a unique logicalId only when intentionally creating a copied/new item.
- Do not place `.platform` beside `item.metadata.json` or `item.config.json` in the same item folder.
- Do not place auxiliary files inside Fabric item folders when expecting Fabric Commit to Git to preserve them; Fabric can delete files that are not part of the item definition.

## Layout And Accessibility Validation

- Verify zero visual bounding-box overlaps within each page.
- Verify every data visual has alt text when supported by the report format.
- Verify every page has a title visual.
- Verify every page has explicit tab order.
- Verify theme contrast/high-contrast implications when theme metadata is generated or changed. If automated contrast validation cannot run, mark it `NOT RUN`.
- Verify sync slicer groups where cross-page filters are used.

## Interaction Validation

- Validate all drillthrough fields against the model symbol table and target pages.
- Validate tooltip page bindings against existing pages, visuals, and fields.
- Validate bookmark state references against existing page and visual names.
- Validate button/navigation actions against existing pages, bookmarks, URLs, or drillthrough targets.
- Validate sync slicer group membership and ensure synced slicers reference compatible fields.
- Validate reset/filter-clear bookmarks when the report uses persistent slicers, bookmarks, or hidden filter states.
- Inspect report/page/visual filters, slicer states, bookmarks, and persisted query state for sensitive values before packaging.
- If the report format stores interactions in unsupported or opaque metadata, preserve existing files, mark the interaction validation scope as limited, and require Desktop/Fabric open validation before strong claims.

## Performance Validation

- Record model and report performance risk signals even when runtime performance tools are unavailable.
- Warn when any page exceeds a reasonable generated-report density threshold, such as more than 12 visible visuals, unless the design is intentionally a dense operational page.
- Warn when high-cardinality columns are visible, used in slicers, or used in legends without justification.
- Warn when DirectQuery/composite/live-connection reports lack documented source, gateway, aggregation, and capacity assumptions.
- Treat actual performance as `NOT RUN` unless the build runs Performance Analyzer export, DAX Studio/server timings, XMLA query diagnostics, Fabric monitoring, or another concrete timing source.
- Do not claim performance optimization from visual count, model shape, or BPA checks alone; those are risk indicators, not timing proof.

## Power BI Desktop Error Triage

Map common Desktop errors to deterministic remediation:

- `Unsupported property - cardinality`: remove `cardinality:` from relationship TMDL and express relationship through supported relationship metadata.
- `Unsupported property - contentType`: remove `contentType:` from culture TMDL or omit the culture file.
- `Unsupported property - description`: remove direct unsupported description properties and keep descriptions in manifest or supported metadata.
- `Property QueryGroup of object "expression <name>" refers to an object which cannot be found`: a generated named expression or partition has `queryGroup: <group>` but no matching `queryGroup <group>` object exists in the TMDL project. Define the missing query group or omit the `queryGroup:` property for compatibility.
- `reportVersionAtImport` schema type error: change PBIR `definition/report.json` so `reportVersionAtImport` matches the declared schema, or regenerate the file from a matching Desktop/Fabric baseline.
- `reportVersionAtImport` schema drift between examples: follow the exact `$schema` in `definition/report.json`; do not copy a schema `3.1.0` theme object into a schema `1.0.0` file.
- `The '<name>' measure cannot be created because a column with the same name already exists` / `PFE_XL_MEASURE_COLUMN_ALREADY_EXIST`: rename the measure, update dependent measures, and update visual `queryRef` values.
- Page or visual disappears after folder rename: restore a PBIR-compliant name and exact folder/JSON identity alignment.
- `Values for the 'pageBinding.name' property must be unique`: assign a unique pageBinding name when copying pages, drillthrough, or page tooltip metadata.
- Bookmarks lose state after copying: ensure copied bookmark references point to copied pages and visuals; otherwise Desktop can remove invalid bookmark state.
- Power Query privacy prompt or firewall error: set source privacy levels, avoid unsafe cross-boundary merges, and do not rely on ignored privacy levels for service semantic models.
- `Cannot read properties of undefined (reading 'customTheme')`: repair report theme metadata. For PBIR-Legacy, ensure top-level parsed `config.themeCollection.baseTheme` exists and `resourcePackages` has matching shared/base theme entries. For PBIR, ensure `definition/report.json` has valid `themeCollection` per schema.
- `Cannot read properties of undefined (reading 'visualContainers')`: verify report storage mode, PBIR versus PBIR-Legacy shape, and whether Desktop can hydrate the report format. A directly authored PBIR folder report with `definition.pbir` version `4.0` can still fail Desktop hydration; use a Desktop/Fabric-created PBIR baseline for modern PBIR, or switch to PBIR-Legacy compatibility with `definition.pbir` version `1.0` and root `report.json` containing `sections[].visualContainers[]`.
- Data loads but no report pages appear: verify `definition.pbir` version, `definition/` versus root `report.json`, page order, and whether Desktop is opening the intended project/version.

## Desktop Smoke Script

When running on Windows with Power BI Desktop installed, run the bundled smoke script after deterministic validators pass:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/powerbi_desktop_smoke.ps1 -ReportPath <project.pbip-or-definition.pbir-or-report.pbix> -OutputDir <validation-dir> -TimeoutSeconds 180
```

Use `-Refresh` only as a best-effort UI refresh check. Power BI Desktop does not expose a supported command-line refresh-and-validate contract. Prefer TOM refresh against the local Desktop model once the Analysis Services workspace port is discovered. The smoke script may contribute to `DESKTOP_VERIFIED` only when the JSON output is `PASS`, a process-bound screenshot is captured or the fallback is clearly labeled, and the result shows no blocking UI or trace-log findings. If the script cannot run, mark Desktop/Open validation as `NOT RUN` and keep the status capped below `DESKTOP_VERIFIED`.

For `DESKTOP_VERIFIED`, require all applicable runtime artifacts:

- `open_validation.json`: Desktop/Fabric/open loader status, process/window or loader identity, screenshot path, blocking/non-blocking findings, and refresh/load method.
- `desktop_row_counts.json` or `row_counts.json`: row counts for key fact and dimension tables after refresh/load.
- `dax_execution_smoke.json`: one live smoke query per non-diagnostic measure, with failures recorded.
- `dax_validation.json`: updated after live smoke and DMV/TOM metadata inspection.
- post-refresh/render screenshot: captured from the target process/window handle where possible.

## Self-Verification Table

Before declaring success, print a markdown table answering each item with `PASS`, `FAIL`, `N/A`, or `NOT RUN`, plus a count. Refuse `VALIDATED` if any `MUST` item fails.

MUST items:

- Power BI lint completed with zero errors.
- Project files are UTF-8 without BOM and generated paths are under Desktop/Fabric limits.
- `.pbi/cache.abf` and `.pbi/localSettings.json` are excluded from deliverables/source control.
- All generated or modified PBIR JSON files validate against declared schemas.
- PBIR folder structure or PBIR-Legacy root `report.json` passes structural validation.
- PBIR `reportVersionAtImport` shape matches the declared schema when present.
- PBIR page/visual names and `pageBinding.name` values are valid and unique.
- All generated or modified TMDL files parse/deserializes through TMDL tooling, or static TMDL lint passes with external parser marked `NOT RUN`.
- Generated Power Query M passes static M lint and Desktop/TOM refresh when refresh tooling is available.
- All generated TMDL `queryGroup:` references resolve to declared query groups when query groups are used.
- Generated Desktop-targeted measures are serialized with single-line DAX expressions or backed by serializer/Desktop fixture proof.
- Every visual `queryRef` resolves where statically checkable.
- Every generated report has at least one page and at least one visual unless explicitly model-only.
- Expected key table row counts are nonzero after Desktop/Fabric load or explicitly justified.
- Zero orphan foreign keys across fact tables.
- Date table is marked.
- No measure references a non-existent column, table, or measure.
- No measure name collides with a column name.
- No ambiguous active relationship paths.
- Zero Critical BPA violations.
- No secrets or credentials are present in generated or modified files.
- No requested visual type is missing from current schema or accepted examples.

SHOULD items:

- Every measure has `formatString`, description, and display folder.
- Every user-facing business measure has synonyms.
- Every numeric column has `summarizeBy` set.
- Every key column is hidden.
- Geography columns have `dataCategory` set.
- Every data visual has alt text.
- Every page has explicit tab order.
- Drillthrough, tooltip, bookmark, button, page navigation, and sync slicer references validate where statically checkable.
- No visual bounding-box overlaps within a page.
- Performance risk scan completed and actual timing marked `PASS` or `NOT RUN`.
- Auto date/time is disabled at model level.
- `discourageImplicitMeasures` is true.
- DAX smoke tests executed if tooling is available.
- Live DMV/TOM measure metadata inspection executed if tooling is available.
- Desktop/Open validation executed if tooling is available, including process-bound screenshot evidence for local Desktop.
- Final manifest and validation files were rewritten after the latest Desktop, refresh, screenshot, and DAX execution outputs.

MAY items:

- Sort-by columns set where helpful.
- Hierarchies set where natural.
- Theme JSON exceeds 50 lines and represents a real theme, not just colors.
