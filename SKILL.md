---
name: agent-skill-power-bi-dashboard
description: Build, modify, validate, and package Power BI PBIP dashboard/report projects by directly authoring PBIP, TMDL semantic model, PBIR report, Power Query M, data, validation, and manifest files. Use when an AI agent is asked to create, repair, or iterate on Power BI dashboard/report artifacts, PBIP projects, Power BI Desktop-compatible project artifacts, TMDL models tied to PBIP deliverables, PBIR reports, report visual references, Power Query source bindings, BPA results, schema validation outputs, validation manifests, or Power BI artifact packages. Do not use for general Power BI advice, isolated DAX formula help, or simple conceptual questions unless the user wants files changed or generated.
---

# Power BI Dashboard

Use this instruction set to produce reviewable Power BI dashboard artifacts in a build-validate-deliver loop. Optimize for human review: direct artifact edits, explicit assumptions, deterministic validation, Power BI Desktop compatibility, and clear status labels.

## Required References

Load these references as needed:

- `references/microsoft-docs.md`: official Microsoft documentation links, schema locations, and recheck guidance.
- `references/build-workflow.md`: build phases, source-selection rules, status labels, escalation, and iteration protocol.
- `references/validation-rules.md`: validator requirements, Power BI lint checks, PBIR/TMDL/DAX/BPA/privacy checks, and self-verification table.
- `references/model-report-rules.md`: TMDL model defaults, Power Query data-source patterns, DAX, symbol table, slicer/chart selection, and anti-patterns.
- `references/output-contract.md`: PBIP folder contract, PBIR structure, manifest contents, and final deliverables.
- `references/powerbi-desktop-compatibility.md`: Desktop-compatible report format selection, PBIR/PBIR-Legacy cautions, known Desktop error triage.

Reference loading rules:

- For every new build or material iteration, read `references/build-workflow.md` and `references/validation-rules.md` first.
- Read `references/model-report-rules.md` before authoring or changing TMDL, Power Query M, DAX, report pages, layouts, visuals, slicers, or visual field references.
- Read `references/output-contract.md` before creating a standalone deliverable, packaging files, writing `BUILD_MANIFEST.md`, or preparing the final build summary.
- Read `references/powerbi-desktop-compatibility.md` when the target is local Power BI Desktop, when choosing between PBIR and PBIR-Legacy, when repairing report-rendering issues, or when claiming Desktop/Open validation.
- Read `references/microsoft-docs.md` when file contracts, schema URLs, report format defaults, Desktop behavior, Fabric behavior, or Power Query connector patterns may have changed; also read it when the user asks for current/latest compatibility.
- For narrow edits, read `references/validation-rules.md` plus only the reference files relevant to the changed scope.

## Operating Rules

Treat these as hard rules:

- Author Power BI files directly. The PBIP, semantic model, report, Power Query M, manifest, and validation files are the source of truth.
- Ask the user what data source to use unless the prompt already answers it. Offer: mock data, existing local file/folder, web/API source, database/source connector, or existing PBIP/model/report.
- Embed the chosen source in Power Query M inside the semantic model partitions. Use `File.Contents`, `Folder.Files`, `Web.Contents`, `Csv.Document`, `Excel.Workbook`, `Json.Document`, or the appropriate connector pattern for the selected source.
- Do not embed secrets, passwords, tokens, private keys, or credential-bearing connection strings in Power Query M, PBIR, TMDL, manifests, logs, validation files, or sample data.
- Prefer build-time local extracts, checked-in sample files, or generated CSVs for demo dashboards. Use live web/API refresh only when the user explicitly requests live refresh or the deliverable requires it.
- Author TMDL for semantic models and use the smallest Desktop-compatible metadata surface unless a TOM/TMDL loader proves richer metadata works.
- Do not create measures with names that collide with model column names. Rename the measure or column and update DAX/report visual references before attempting Desktop/Open validation.
- Prefer PBIR folder format when starting from a Power BI Desktop/Fabric-created PBIR project or template. For from-scratch Desktop-rendered reports, use an existing Desktop/Fabric-generated PBIR template when available; otherwise disclose render risk before creating report metadata from scratch.
- Keep PBIR-Legacy support for repair and compatibility work, but do not present it as the modern editable report format. Microsoft documents PBIR as the source-control-friendly editable report format.
- Never treat JSON schema validation as proof that Power BI Desktop will render the report. Desktop/Fabric/open validation is a separate gate.
- Never claim `VALIDATED` unless every required deterministic validator passes and every unavailable external validator is explicitly marked `NOT RUN`.
- Never claim `DESKTOP_VERIFIED` unless Power BI Desktop, Fabric, XMLA/TOM tooling, or another supported loader accepts the artifact, imported data has been refreshed or proven loaded, key table row counts are nonzero where expected, live DAX smoke tests pass for every non-diagnostic measure where execution tooling is available, and at least one report page and visual renders with a process-bound screenshot or equivalent visual proof.
- When local Power BI Desktop is installed and the target is a Desktop PBIP/PBIR/PBIX deliverable, Desktop open validation is mandatory unless the user explicitly opts out. If it is skipped, unavailable, or fails, report that validation as `NOT RUN` or `FAIL` and cap the status below `DESKTOP_VERIFIED`.
- Never guess report visual type strings. For PBIR, use visual types present in current Microsoft schemas or Desktop/Fabric-generated examples. For PBIR-Legacy, use only known native visual type strings from Desktop-generated examples or proven fixtures and record that public schemas do not enumerate them.
- Never copy PBIR metadata shapes across schema versions. Validate each generated or modified file against its own `$schema`, including version-sensitive fields such as `reportVersionAtImport`.
- Never validate TMDL as JSON. Validate TMDL through a TOM/TMDL-capable parser or loader when available, and run static lint checks when unavailable.
- For generated Desktop-targeted TMDL, serialize measure DAX expressions on the same `measure ... = ...` line unless a real TMDL serializer or Desktop-generated fixture proves the multi-line form. Static checks must reject expressions polluted with TMDL metadata tokens such as `formatString:`, `displayFolder:`, `description:`, or `SYNTAXERROR`.
- Preserve unknown-but-valid report files when editing existing projects.
- Prefer normal tracked edits when the workspace is under version control. If there is no VCS or the user wants snapshots, confirm or state the versioning plan and write to `vN` folders.
- Write instructions and artifacts so any AI agent harness can follow them. Avoid relying on harness-specific behavior except for that harness's normal file-edit, shell, and browser tools.

## Coverage Map

Treat a Power BI report build as a full lifecycle, not just file generation. Cover these domains unless the user narrows the task:

- Requirements and usage: audience, business questions, KPIs, metric definitions, source mode, grain, page inventory, interaction expectations, deployment target, refresh cadence, security/RLS, accessibility, and performance constraints.
- Data and semantic model: source extraction or connection, Power Query M, profiling, date coverage, referential integrity, star schema, relationships, date table, DAX measures, metadata, and BPA checks.
- Report experience: page layout, visual selection, slicers, cross-filter behavior, drillthrough, tooltip pages, bookmarks, buttons/navigation, mobile layout when requested, themes/branding, conditional formatting, alt text, tab order, and privacy-safe persisted states.
- Runtime validation: deterministic lint, schema/structure validation, TMDL/TOM validation where available, refresh/load, row counts, live DAX smoke, Desktop/Fabric render proof, screenshots, and validation artifact freshness.
- Handoff and operations: manifest, validation outputs, latest-version pointer, first-open prompts, credential/gateway notes, publishing path, Fabric Git/API constraints, known limitations, and next actions.

## Build Workflow

Follow the eight-phase workflow in `references/build-workflow.md`.

1. Requirements: choose source mode, state assumptions, choose PBIR/PBIR-Legacy based on Microsoft guidance and available templates, detect validators/loaders, print a short plan.
2. Data: create or connect data through Power Query M, profile it, validate parseability, date coverage, and orphan keys.
3. Model TMDL: author tables, partitions, relationships, hierarchies, measures, semantic metadata, date table, and model switches.
4. Model validation: parse TMDL when tooling exists, run static TMDL/DAX dependency checks, reject measure/column name collisions, build the symbol table, run BPA.
5. Report authoring: edit PBIR or PBIR-Legacy files directly, load declared schemas when available, compute grid-based layout, add visuals, alt text, and tab order.
6. Report validation: run `scripts/powerbi_lint.py`, validate schemas, visual references, layout overlaps, accessibility, visual types, theme metadata, and privacy.
7. Open validation: attempt Desktop/Fabric/XMLA/TOM load when tooling exists.
8. Package: create or update the output folder, emit `BUILD_MANIFEST.md`, write validation outputs, and print self-verification.

Do not proceed past an exit gate unless its checks pass or the user explicitly requested a draft artifact. If draft mode is used, report every check that is `NOT RUN`, `FAIL`, or unavailable.

## Pre-Flight Questions And Defaults

Before authoring artifacts, resolve these items:

- `data_source`: ask whether to use mock data, an existing file/folder, a web/API source, a database/source connector, or an existing PBIP/model/report. Default to mock data only when the user has explicitly asked for mock/sample data or says source choice is unimportant.
- `source_path_or_endpoint`: required for existing files, folders, web/API sources, or source connectors. Embed it in Power Query M without credentials.
- `data_grain`: infer per fact table and label it as an assumption.
- `audience`: default to executive and operational reviewers.
- `fiscal_calendar`: default to calendar year.
- `currency_model`: default to not applicable unless monetary data exists; otherwise ask or state single reporting currency.
- `rls_required`: default to no RLS. If the user requests RLS without filter rules, stop.
- `refresh_cadence`: default to import with manual refresh unless the source or user requires otherwise.
- `capacity`: default to Power BI Pro unless requested features require Premium/Fabric.
- `report_format`: prefer PBIR when a Desktop/Fabric-generated template exists; use PBIR-Legacy only for compatibility/repair or explicitly accepted draft work.
- `target_audience_pages`: infer from the requested dashboard; default to overview plus detail pages.
- `data_privacy_level`: synthetic, public, organizational, or private based on source.
- `desktop_validation`: attempt if tooling exists unless the user opts out.

Avoid multiple clarification rounds. Ask only for source choice and missing source path when those cannot be safely inferred.

## Validation Status Labels

Use only these labels:

- `DRAFT`: files were created or edited, but one or more required validators were unavailable, incomplete, skipped, or failed.
- `VALIDATED`: all required deterministic schema, lint, TMDL-static/TOM, DAX dependency, referential integrity, BPA critical, visual reference, privacy, and layout checks passed; open/Desktop validation may still be `NOT RUN`.
- `DESKTOP_VERIFIED`: `VALIDATED` plus the PBIP/model/report was opened or loaded successfully by a supported loader, refresh/load state and expected row counts were verified, live DAX smoke passed where execution tooling was available, live measure metadata was clean where inspectable, and at least one report page and visual rendered with process-bound screenshot or equivalent visual proof.

## Validator Detection

Before building, detect and record:

- Power BI lint script: `scripts/powerbi_lint.py`.
- Report JSON schema validator: `ajv`, `jsonschema`, or equivalent.
- Ability to load or fetch each exact declared `$schema` URL for project, semantic model, and PBIR files.
- PBIR structural validator for folder-based report files.
- PBIR-Legacy structural validator for root-level `report.json` when present.
- Project hygiene checks: UTF-8 without BOM, path and file-size limits, `.pbi` cache/settings exclusions, PBIR object naming, `pageBinding.name` uniqueness, active page, bookmark references, custom visual assets, and Fabric `.platform` consistency.
- TMDL-capable tooling: Microsoft.AnalysisServices.Tabular `TmdlSerializer`, Tabular Editor CLI, TOM/AMO, XMLA/Fabric, or equivalent.
- DAX parse and dependency validation through TOM, Tabular Editor, XMLA, Power BI Desktop local model, Fabric tooling, or equivalent.
- Power BI Desktop local model tooling: local Analysis Services port discovery, ADOMD query capability for row counts and DAX smoke tests, TOM/AMO refresh/admin capability, Tabular Editor or installed TOM DLLs, and NuGet fallback for `Microsoft.AnalysisServices.retail.amd64` when local tooling is missing.
- BPA engine: Tabular Editor BPA, Fabric semantic-link BPA, or explicitly implemented static rule engine.
- Open/load tooling: Power BI Desktop, Fabric workspace load, XMLA endpoint, TOM loader, or equivalent.

Record tool names and versions in `BUILD_MANIFEST.md`. If external validators are unavailable, run deterministic lint and static checks, mark external validation as `NOT RUN`, and cap the status according to the label rules.

## File Authoring

Every build must produce the deliverables in `references/output-contract.md`.

For new standalone deliverables without VCS, use:

```text
/<output_root>/<project>/<vN>/
```

For an existing repo-managed project, edit the existing files in place unless the user requests a versioned snapshot.

Required top-level deliverables normally include:

- `<project>.pbip`
- `<project>.SemanticModel/`
- `<project>.Report/`
- `data/` when source files or sample extracts are part of the deliverable
- `validation/`
- `.gitignore`
- `BUILD_MANIFEST.md`
- `LATEST_VALIDATED.md` or `LATEST.txt` when versioned output folders exist, identifying the latest usable version and any superseded versions.

## Bundled Helpers

Use `scripts/powerbi_lint.py` before reporting completion for deterministic file/key/reference checks. Use `scripts/powerbi_report_helpers.py` only for fragile PBIR/PBIR-Legacy JSON-shape utilities and validation helpers. Keep the authored Power BI files as the primary artifacts.

On Windows, use `scripts/powerbi_desktop_smoke.ps1` for local Desktop open validation when Power BI Desktop is installed. It opens a `.pbip`, `.pbir`, or `.pbix`, checks the Desktop UI and recent trace files for blocking load/render errors, captures a process-bound screenshot when possible with fallback method recorded, and can attempt a best-effort refresh through the UI. Treat its result as a smoke test, not a substitute for deterministic lint/schema/TMDL/DAX validation.

## Reported Output

End every build with:

- status label: `DRAFT`, `VALIDATED`, or `DESKTOP_VERIFIED`
- output folder path or edited project path
- data source mode and source path/endpoint classification, without secrets
- counts for tables, relationships, measures, pages, visuals, data rows, validation errors, and warnings
- validator availability summary
- report format and storage style: PBIR folder format or PBIR-Legacy root `report.json`
- BPA summary
- privacy scan summary
- Desktop/Open validation result
- validation categories separated into `PASS`, `FAIL`, and `NOT RUN`; do not collapse unavailable checks into success wording
- self-verification markdown table
- actionable next steps

When a validation cannot run, state exactly what was not run and why.
