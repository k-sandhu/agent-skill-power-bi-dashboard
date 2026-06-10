# Validation And Delivery

What must pass before claiming each status label, what a deliverable contains, and
when to stop and ask. The principle behind all of it: an explicit `NOT RUN` is always
acceptable; implied success never is.

## Contents

- Validation Gates
- Optional Stronger Tooling
- Deliverable Layout
- BUILD_MANIFEST.md
- Versioning
- Escalation Triggers

## Validation Gates

`VALIDATED` requires all of these, every one checkable without Power BI installed:

- `scripts/powerbi_lint.py` reports zero errors (warnings go in the manifest). The
  linter covers project shape, TMDL presence and unsupported-property hazards,
  Power Query M red flags, measure/column collisions, measure metadata pollution,
  visual references against the model symbol table, layout overlap, tab order,
  PBIR naming, privacy patterns, path limits, and cache-file exclusions.
- `scripts/powerbi_report_helpers.py validate` passes for PBIR-Legacy reports.
- Sample/extract data files parse, fact foreign keys resolve to dimensions (zero
  orphans), and fact dates fall inside the Date table range. Record row counts.
- No secrets or unreviewed PII patterns anywhere in the project.

`DESKTOP_VERIFIED` additionally requires `scripts/powerbi_desktop_smoke.ps1` JSON
`status` of `PASS` — which requires the Desktop window to bind to the project name,
not merely open — with the screenshot showing pages and visuals. With `-Refresh`,
data load is also proven; without it, report that refresh was not exercised. If
Desktop is installed and the target is a Desktop deliverable, the smoke test is
mandatory unless the user opts out; if it is skipped or fails, the status caps at
`VALIDATED` or `DRAFT` and the report says why.

Anything else (schema validation against declared `$schema` URLs, TMDL parsing
through TOM, live DAX queries, BPA engines) is bonus evidence: run it when tooling
exists, record it as `NOT RUN` when it does not, and never let its absence silently
upgrade a status.

## Optional Stronger Tooling

When available, prefer stronger validation and record tool + version in the manifest:

- JSON schema validator (`jsonschema`, `ajv`) for PBIR files that declare `$schema`.
- TMDL parse/deserialize via Tabular Editor, TOM/AMO DLLs, or
  `Microsoft.AnalysisServices.Tabular.TmdlSerializer`.
- Live row counts and DAX smoke (`EVALUATE ROW("v", [Measure])`) via ADOMD against
  the Desktop local Analysis Services instance; prefer TOM `RequestRefresh(Full)`
  over XMLA `ProcessFull` for refresh.

## Deliverable Layout

```text
<project>/
  <project>.pbip
  <project>.SemanticModel/
    definition.pbism
    definition/  (database.tmdl, model.tmdl, relationships.tmdl, tables/*.tmdl)
  <project>.Report/
    definition.pbir
    report.json            # PBIR-Legacy (template default), or definition/ for PBIR
  data/
    generated/             # deterministic samples or build-time extracts
    raw/                   # only when source files are part of the deliverable
  validation/
    powerbi_lint.json
    powerbi_desktop_smoke.json + .png   # when the smoke test ran
  .gitignore               # excludes **/.pbi/localSettings.json and **/.pbi/cache.abf
  BUILD_MANIFEST.md
```

Never package `.pbi/cache.abf` or `.pbi/localSettings.json`. Keep auxiliary files
(data/, validation/, manifest) outside the `.SemanticModel` and `.Report` item
folders so Fabric Git integration cannot delete them.

## BUILD_MANIFEST.md

One page, honest, current. Rewrite it whenever validation outputs change (the linter
flags a manifest older than validation artifacts). Sections:

- **Build**: project name, path, timestamp, status label.
- **Source**: mode (mock_data / local_file / local_folder / web_api /
  database_or_connector / existing_project), path or endpoint class (no secrets),
  expected first-open prompts (file access, credentials, privacy levels).
- **Assumptions**: data grain, audience, calendar, currency, refresh, capacity, and
  every default chosen because the prompt was silent.
- **Model**: tables, relationships, measures, date range, row counts.
- **Report**: pages with their roles, visual count by page, interaction notes
  (slicer scope, drillthrough/tooltip/bookmark targets when used).
- **Validation**: lint result; Desktop/open result or NOT RUN with reason; anything
  else run or NOT RUN. PASS / FAIL / NOT RUN — never blend the categories.
- **Limitations and next steps**: unavailable validators, warnings, RLS/refresh/
  publishing work not done, recommended human checks.

## Versioning

- Under version control: edit in place; normal tracked diffs are the history.
- No VCS, or the user asks for snapshots: write versioned folders
  `<output_root>/<project>/v<N>/` and maintain `LATEST.txt` at the project root
  naming the current usable version, its status, and superseded versions.
- Never silently overwrite a finalized version folder.

## Escalation Triggers

Stop and present options (with one recommendation) instead of guessing, when:

- A named source file, folder, endpoint, or existing project path is missing.
- The source needs credentials that cannot be left to Power BI credential storage.
- RLS is requested without filter rules.
- The request needs a Premium/Fabric-only feature on Pro capacity.
- Time intelligence is requested but no plausible fact date column exists.
- A requested visual type has no known-good shape in the snippets, the template, or
  a Desktop-generated example.
- Real data would persist into report metadata (filters/slicer state) beyond what
  the user supplied for the report.
- `.pbi/unappliedChanges.json` exists and edits would conflict with it.

Otherwise: pick the safe default, label the assumption, keep building.
