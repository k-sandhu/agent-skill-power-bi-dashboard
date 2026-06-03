# Build Workflow

Use this workflow for new builds and material iterations. Each phase has an entry gate and exit gate. Do not proceed past an exit gate unless it passes or the user explicitly requested a `DRAFT`.

## Contents

- Priority Levels
- Phase 1: Requirements
- Phase 2: Data And Power Query
- Phase 3: Model TMDL
- Phase 4: Model Validation
- Phase 5: Report Authoring
- Phase 6: Report Validation
- Phase 7: Open Validation
- Phase 8: Package
- Escalation Triggers
- Iteration Protocol

## Priority Levels

- `MUST`: violation is a build failure; refuse to ship the artifact.
- `SHOULD`: warning surfaced to the user; shipping is allowed.
- `MAY`: discretionary, no warning required.
- `NEVER`: hard prohibition independent of context.

## Phase 1: Requirements

Entry: user prompt received.

Actions:

- Parse the user intent into pre-flight answers.
- Extract or infer the report charter: audience, business questions, KPI/metric list, page inventory, decision workflow, interaction expectations, security/RLS needs, deployment target, and success criteria.
- Ask for data source mode when not explicit: mock data, existing local file/folder, web/API source, database/source connector, or existing PBIP/model/report.
- Ask for a source path, folder path, endpoint, or existing project path when needed.
- State assumptions where the prompt is ambiguous.
- Choose output root with short paths when the target is Desktop or Fabric Git; avoid direct OneDrive/SharePoint Desktop save targets unless the user accepts sync risk.
- Choose report format:
  - Prefer PBIR folder format when using an existing Desktop/Fabric-created PBIR project or template.
  - Use PBIR-Legacy only for repair/compatibility work or explicitly accepted draft work.
  - If no Desktop/Fabric PBIR template is available for a from-scratch rendered report, disclose the render risk and recommend creating a minimal template in Power BI Desktop first.
- Check `references/microsoft-docs.md` if the exact file shape or Desktop behavior may have changed.
- Detect validators and loaders.
- On Windows, detect whether Power BI Desktop is installed. If installed and the output is a Desktop PBIP/PBIR/PBIX deliverable, plan Desktop open validation unless the user explicitly opts out.
- Detect local model tooling separately: Analysis Services workspace port discovery, ADOMD query support, TOM refresh/admin support, Tabular Editor, installed TOM/AMO DLLs, and NuGet TOM package fallback.
- Output a one-paragraph build plan.

Exit gate:

- Source mode and source path/endpoint/template are resolved or explicitly mocked.
- Report charter is documented as explicit user input or labeled assumptions.
- Build plan committed.
- Validator availability recorded.

## Phase 2: Data And Power Query

Entry: requirements resolved.

Actions:

- Create or connect data according to the selected source mode.
- For mock data, create deterministic sample files under `/data/generated/` and embed those paths in Power Query M.
- For existing local files or folders, reference the user-provided path with `File.Contents` or `Folder.Files`.
- For web/API sources, use `Web.Contents` with `RelativePath`, `Query`, and `ApiKeyName` where appropriate; never embed secret values.
- For demo deliverables that do not require live refresh, prefer extracting web/API data at build time into local CSV/JSON files under `/data/generated/` or `/data/raw/` and load those local files in Power Query. Use runtime web calls only when live refresh is explicit.
- For Excel, CSV, JSON, or folder sources, use the official Power Query functions listed in `microsoft-docs.md`.
- Create `/data/` only when files are part of the deliverable.
- Compute row counts, date ranges, null rates, distinct counts, and FK resolution per table when data is available locally.
- Validate parseability for local CSV/Excel/JSON/Parquet extracts where practical.
- Validate all fact date columns are covered by the date table range.
- For multiple-source queries, identify privacy levels and flag cross-boundary merges that could trigger Power Query firewall prompts.
- Refuse to proceed if any orphan foreign key exists unless the user accepts a draft and the issue is documented.
- Write `data_profile.json`, `orphan_key_report.json`, `row_counts.json`, and `date_range_report.json` when applicable.

Exit gate:

- Power Query source expressions are present in semantic model partitions.
- Data validation report printed or documented as `NOT RUN` with reason.
- Zero orphan foreign keys unless explicitly accepted as draft.
- Fact date ranges covered by date table.

## Phase 3: Model TMDL

Entry: data source and profile are resolved.

Actions:

- Author TMDL files directly in the semantic model `definition\` folder.
- Define tables, columns, partitions, data types, data categories, hidden flags, key flags, summarize-by, and sort-by metadata.
- Define single-direction relationships by default.
- Reject ambiguous active paths.
- Document any bidirectional filtering exception.
- Define natural hierarchies on dimensions.
- Define explicit DAX measures with format strings, display folders, descriptions, and synonyms documented in manifest or metadata where supported.
- Reject measure names that collide with any model column name before report authoring.
- Use shared named expressions and query groups only when needed. If generated TMDL uses `queryGroup:` on an expression or partition, emit the referenced `queryGroup` object too.
- Add calculation groups only when required for time intelligence or reusable metric logic.
- For composite, Direct Lake, or synced semantic objects, preserve Desktop/Fabric-generated synchronization metadata such as `changedProperties` and `PBI_RemovedChildren`.
- Mark the date table.
- Apply model defaults from `model-report-rules.md`.

Exit gate:

- TMDL parses/deserializes through TMDL/TOM-capable tooling when available, otherwise static TMDL lint passes.
- No DAX dependency errors in static checks.
- Zero Critical BPA violations.

## Phase 4: Model Validation

Entry: TMDL authored.

Actions:

- Run TMDL parse/deserialization validation when tooling exists.
- Run static TMDL lint for required files, unsupported Desktop properties, unresolved query group references, and relationship/date-table metadata.
- Validate referential integrity across relationships.
- Construct the model symbol table from parsed model where possible, otherwise from direct-authored TMDL files with a draft caveat.
- Check every DAX measure for parse/dependency errors where tooling exists; otherwise run static dependency checks.
- Check every measure name against all model column names case-insensitively and reject collisions.
- Run DAX smoke tests where execution tooling is available.
- When DAX execution smoke runs, persist the exact results in `dax_execution_smoke.json` and update `dax_validation.json` after the live execution phase.
- Inspect live measure metadata through DMV/TOM when available and fail if any measure expression contains TMDL metadata pollution such as `formatString:`, `displayFolder:`, `description:`, or `SYNTAXERROR`.
- Run BPA rules.
- Print model metrics: table count, relationship count, measure count, visible column count, hidden column count, estimated size, high-cardinality visible columns.
- Write `model_validation.json`, `bpa_results.json`, and `dax_validation.json`.

Exit gate:

- Zero TMDL errors from available tooling or static lint.
- Zero DAX dependency errors.
- Zero measure/column name collisions.
- Zero Critical BPA violations.
- Important and Recommended BPA warnings recorded in the manifest.

## Phase 5: Report Authoring

Entry: model validated enough for report work.

Actions:

- Edit report files directly.
- For PBIR folder format:
  - Load exact `$schema` URLs from generated or existing files.
  - Preserve all unknown-but-valid files.
  - Preserve existing page, visual, bookmark, and binding object names unless intentionally copying or creating new objects.
  - Write one file per report/page/visual per PBIR convention.
  - Use Desktop/Fabric-generated object names and visual type examples when possible.
- For PBIR-Legacy:
  - Treat `report.json` as compatibility metadata, not a modern externally documented report format.
  - Ensure root `report.json` has `sections[].visualContainers[]`.
  - Ensure top-level stringified `config` includes Desktop-compatible theme metadata when targeting Desktop.
  - Ensure each visual container has stringified `config`, `filters`, `x`, `y`, `z`, `width`, and `height`.
- Define a layout grid: page sizes, gutters, row heights, column widths, spacing rules.
- Choose visual types from data shape.
- Define page roles before placing visuals: overview, diagnostic/detail, drillthrough, tooltip, mobile, or exception/risk page.
- Define the visual interaction map: slicer scope, cross-filter/cross-highlight behavior, drillthrough targets, tooltip pages, bookmarks, buttons, page navigation, and reset/filter-clear behavior.
- Avoid custom visuals unless explicitly requested; if used, include matching assets and document licensing/tenant risk.
- Use a real report theme when branding matters; include enough theme metadata to cover data colors, text, background, visual headers, and high-contrast/accessibility implications.
- Add conditional formatting only when it encodes a documented metric rule, threshold, or status. Record hardcoded thresholds in the manifest.
- When copying pages, visuals, bookmarks, drillthrough, or tooltip metadata, validate copied references and unique `pageBinding.name` values.
- Add alt text to every data visual when the format supports it.
- Set tab order explicitly per page.
- Set sync slicer groups for cross-page filters where appropriate.
- Create mobile layout metadata only from an existing Desktop-generated baseline or when a known report format supports it; otherwise mark mobile validation `NOT RUN`.

Exit gate:

- PBIR: every generated or modified JSON file with a declared `$schema` validates against that schema.
- PBIR-Legacy: root `report.json` passes structural and theme lint; every stringified visual `config` parses and resolves field references against the model symbol table or direct-authored TMDL symbol table.

## Phase 6: Report Validation

Entry: report files authored.

Actions:

- Run `scripts/powerbi_lint.py <project-or-version-root> --format json`.
- Validate schema for each PBIR JSON file.
- Verify PBIR schema-constrained metadata types, including schema-version-specific `definition/report.json` `reportVersionAtImport`.
- Verify PBIR object names, `activePageName`, `pageBinding.name` uniqueness, bookmark references, custom visual assets, service size limits, UTF-8 without BOM, `.pbi` exclusions, and Fabric Git constraints when applicable.
- Validate PBIR-Legacy structure when root-level `report.json` is used.
- Verify every `queryRef` resolves to the semantic model symbol table where statically possible.
- Verify no visual bounding boxes overlap within a page.
- Verify every generated report has at least one page and at least one data or title visual unless explicitly model-only.
- Verify every data visual has alt text when supported.
- Verify every page has a title visual.
- Verify every page has explicit tab order.
- Verify interaction references: drillthrough targets, tooltip page bindings, bookmark targets, button actions, sync slicer groups, and reset/filter-clear bookmarks.
- Verify theme/resource references, custom visual declarations, and persisted filter/slicer/bookmark state for privacy-safe values.
- Record report performance risk signals: too many visuals per page, high-cardinality fields used in slicers, expensive visual-level filters, DirectQuery/composite constraints, and missing aggregations where applicable.
- Verify visual types come from current PBIR schema or known Desktop/Fabric-generated examples.
- Inspect PBIR filters and slicer states for persisted sensitive values.
- Write `report_validation.json`, `visual_reference_validation.json`, `interaction_validation.json`, `layout_validation.json`, `accessibility_validation.json`, `performance_validation.json`, `privacy_scan.json`, and `powerbi_lint.json`.

Exit gate:

- Zero schema errors.
- Zero deterministic lint errors.
- Zero unresolved visual references where statically checkable.
- Zero layout overlap errors.
- Zero broken interaction references where statically checkable.
- Zero privacy rule violations.

## Phase 7: Open Validation

Entry: model and report validation passed.

Actions:

- If Power BI Desktop, Fabric, XMLA, TOM, or another supported loader is available, attempt to open or load the PBIP/model/report.
- If local Power BI Desktop is installed and the target is a local Desktop deliverable, open the exact `.pbip`, `.pbir`, or `.pbix` that will be delivered. Do not deliver only after static validation unless the user opted out or explicitly accepted a draft.
- For local Desktop targets, verify all runtime layers separately:
  - Desktop opens the artifact with no blocking UI or trace-log errors.
  - Imported tables refresh or are proven loaded.
  - Expected key tables have row counts after refresh/load; blank or zero-row fact/dimension tables require investigation.
  - Every non-diagnostic measure executes through a live DAX smoke query when ADOMD/XMLA/Fabric tooling is available.
  - Live DMV/TOM measure expressions do not contain TMDL metadata pollution.
  - At least one report page and one visual render. A model-only load is not Desktop report validation.
- Prefer TOM `RequestRefresh(Full)` for Desktop local model refresh after discovering the newest Analysis Services workspace/port tied to the target Desktop process. Use ADOMD for row-count and DAX queries. Use XMLA `ProcessFull` only when proven compatible with the model metadata mode; use ribbon/UI refresh only as a fallback and label it best effort.
- Capture screenshots by the target Desktop process/window handle when possible; foreground/primary-screen screenshots are fallback evidence only and must be labeled as such.
- Record whether the artifact is accepted, rejected, or auto-corrected.
- Record blocking and non-blocking errors.
- If no loader is available, mark Desktop/Open validation as `NOT RUN`.
- Rewrite `open_validation.json`, `row_counts.json` or `desktop_row_counts.json`, `dax_validation.json`, `dax_execution_smoke.json`, `self_verification.json`, and the manifest after each runtime validation phase so final artifacts do not retain stale `NOT RUN` statuses.

Exit gate:

- If loader is available: load succeeds with no blocking errors, refresh/load state is known, required row counts are present, live DAX smoke passes where execution tooling is available, and visual render evidence is captured.
- If loader is unavailable: status cannot exceed `VALIDATED`.

## Phase 8: Package

Entry: required validations passed or user explicitly requested `DRAFT` output.

Actions:

- If working outside VCS, create or update a versioned output folder as agreed.
- If working inside VCS, edit in place unless the user requests a snapshot.
- Emit `BUILD_MANIFEST.md` with report charter, assumptions, source mode, source path/endpoint classification, tooling, schema URLs, validation summary, BPA findings, privacy findings, accessibility/performance/security/deployment notes, known limitations, expected first-open prompts, official-doc review date, and next steps.
- For versioned output, emit or update `LATEST_VALIDATED.md` or `LATEST.txt` at the project output root with the latest usable version path, status, validation timestamp, and superseded versions. Link only the final usable version in the completion report.
- Emit final self-verification table.
- Print actionable next steps and a validation summary with explicit `PASS`, `FAIL`, and `NOT RUN` buckets.

Exit gate:

- Output folder or edited project exists.
- Manifest created or updated.
- Packaged artifacts exclude local cache/settings files and do not place auxiliary validation files inside Fabric item folders.
- Final status label is `DRAFT`, `VALIDATED`, or `DESKTOP_VERIFIED`.

## Escalation Triggers

Stop and surface options when:

- The request requires a Premium/Fabric-only feature on Pro capacity.
- The data source choice is missing and cannot be safely defaulted.
- Required source path, endpoint, or connection details are missing.
- The source requires credentials or secrets that cannot be safely stubbed.
- The source combines multiple privacy zones and the user has not accepted the privacy/gateway implications.
- Data has a structural issue that cannot be resolved mechanically, such as no plausible fact date column for requested time intelligence.
- A requested visual type is absent from current Microsoft schemas or available Desktop/Fabric-generated examples.
- PBIR schema validation fails on a known typed property such as `reportVersionAtImport`; fix the file to match the exact declared schema before continuing.
- A semantic model loader rejects a measure because a column with the same name exists (`PFE_XL_MEASURE_COLUMN_ALREADY_EXIST`); rename the measure and update every dependent DAX expression and report field reference.
- A semantic model loader reports `Property QueryGroup of object "expression <name>" refers to an object which cannot be found`; either define the missing `queryGroup` object or remove the `queryGroup:` property from generated expressions/partitions.
- PBIR page/visual folders are renamed, copied, or generated with invalid names; restore compliant names and matching JSON `name` fields.
- Copied PBIR pages/bookmarks/drillthrough/page tooltip metadata contain duplicate `pageBinding.name` or references to missing visuals.
- Fabric Git target would exceed path/file-size/depth limits, duplicate logical IDs, or mix `.platform` with legacy system files.
- `.pbi/unappliedChanges.json` exists and would overwrite externally edited Power Query expressions.
- The user requests direct authoring of PBIR from scratch without a Desktop/Fabric-created baseline and wants Desktop render assurance.
- Power BI Desktop throws `Cannot read properties of undefined (reading 'visualContainers')`; verify report storage mode and use a Desktop/Fabric PBIR template or PBIR-Legacy compatibility repair with `definition.pbir` version `1.0` and root `report.json`.
- Power BI Desktop throws `Cannot read properties of undefined (reading 'customTheme')`; add or repair report theme metadata and resource package entries.
- Estimated model size exceeds the capacity memory limit.
- A `MUST` rule cannot be satisfied.
- RLS is requested without filter rules.
- Sensitive real data would be persisted into PBIR metadata.
- TMDL/PBIR validation tooling is unavailable and the user requested a Desktop-verified artifact rather than a draft/validated artifact.

When stopping, present the issue, viable options, and one recommended option. Do not silently degrade.

## Iteration Protocol

For changes to existing builds:

- Identify the smallest safe scope: source query, model, table, measure, relationship, page, visual, theme, or manifest.
- Prefer scoped diffs over wholesale rewrites.
- Read existing TMDL/PBIR before editing.
- Preserve user modifications and unknown-but-schema-valid files.
- Re-run only validations relevant to the changed scope plus `powerbi_lint.py`.
- Increment the version only for requested snapshots, model schema changes, material report structure changes, reproducibility changes, or already-finalized package changes.
- Modify cosmetic-only changes in place unless the user requests a new version.
- If validation tooling is unavailable, mark the result according to the status label rules and list validations not run.
