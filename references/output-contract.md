# Output Contract

Every build must produce a reviewable PBIP project or a clearly scoped edit to an existing PBIP project. Power BI files are authored directly and are the source of truth.

## Contents

- Versioning
- Folder Structure
- Data Source Contract
- Report Structure
- BUILD_MANIFEST.md
- First-Open Prompts
- Completion Report Contract

## Versioning

- If the workspace is under VCS, prefer normal tracked edits in the existing project unless the user asks for a snapshot.
- If there is no VCS, or the user wants a standalone deliverable, use a versioned folder:

```text
/<output_root>/<project>/<vN>/
```

- Do not silently overwrite a finalized version folder.
- For small repair iterations, create a new `vN` only when the previous version has been handed to the user or the user asks for version history.

## Folder Structure

Expected standalone deliverable:

```text
/<output_root>/<project>/<vN>/
  <project>.pbip

  <project>.SemanticModel/
    definition.pbism
    definition/
      database.tmdl
      model.tmdl
      relationships.tmdl
      expressions.tmdl              # optional; include only for shared/named expressions
      queryGroups.tmdl              # optional; include only when queryGroup references are used
      tables/
        <TableName>.tmdl
      cultures/
        en-US.tmdl                 # optional; omit if not needed or unsupported by Desktop loader

  <project>.Report/
    definition.pbir

    # PBIR folder format, preferred when based on Desktop/Fabric-created PBIR:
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
      bookmarks/
      reportExtensions.json
    StaticResources/
      RegisteredResources/
      SharedResources/
        BaseThemes/
          <theme>.json

    # PBIR-Legacy compatibility format, only when present or explicitly chosen:
    report.json

  data/
    raw/
    generated/
    transformed/
    README.md
    data_profile.json

  validation/
    schemas/
    powerbi_lint.json
    row_counts.json
    date_range_report.json
    orphan_key_report.json
    model_validation.json
    dax_validation.json
    bpa_results.json
    report_storage_validation.json
    report_validation.json
    visual_reference_validation.json
    layout_validation.json
    privacy_scan.json
    open_validation.json

  .gitignore
  BUILD_MANIFEST.md
```

Optional folders/files may be omitted only when not applicable, but the manifest must explain omissions that affect review.

If `expressions.tmdl` or partition metadata contains `queryGroup:` properties, the deliverable must also declare matching `queryGroup` objects or omit the `queryGroup:` properties. Do not leave named expressions pointing at missing query groups.

Never package local/user/cache files as deliverables:

- `<project>.SemanticModel/.pbi/localSettings.json`
- `<project>.SemanticModel/.pbi/cache.abf`
- `<project>.Report/.pbi/localSettings.json`

Surface `<project>.SemanticModel/.pbi/unappliedChanges.json` if it exists; do not ignore it because applying it in Desktop can overwrite externally edited Power Query expressions.

## Data Source Contract

Record the selected source mode in the manifest:

- `mock_data`: deterministic sample files under `data/generated/`, loaded by Power Query M using `File.Contents` or table literals only when appropriate for tiny samples.
- `local_file`: user-provided file path loaded by Power Query M using `File.Contents` plus the appropriate parser, such as `Csv.Document`, `Excel.Workbook`, or `Json.Document`.
- `local_folder`: user-provided folder path loaded by `Folder.Files`.
- `web_api`: endpoint loaded by `Web.Contents`; use `RelativePath`, `Query`, and `ApiKeyName` patterns; never embed secret values.
- `database_or_connector`: connector expression with no embedded credentials; document first-open credential prompts.
- `existing_project`: source is an existing PBIP/model/report; preserve unknown files.

If a source path is required and missing, ask the user before authoring the semantic model.

## Report Structure

Choose one report storage pattern and record it in the manifest.

### PBIR Folder Format

Use this when editing an existing Desktop/Fabric-generated PBIR project, starting from a Desktop/Fabric-generated PBIR template, or when the user accepts PBIR draft risk from direct authoring:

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
    bookmarks/
    reportExtensions.json
  StaticResources/
```

Rules:

- `definition.pbir` uses version `4.0+`.
- Validate every generated or modified PBIR JSON file against its declared `$schema`.
- Validate schema-version-specific typed fields such as `themeCollection.*.reportVersionAtImport`.
- Validate PBIR naming conventions, `pages.json.activePageName`, unique `pageBinding.name` values, bookmark references, and custom visual/resource package references.
- Keep report files under PBIR service limits: 1,000 pages, 1,000 visuals per page, 1,000 resource package files, 300 MB resource packages, and 300 MB report files.
- Preserve unknown-but-valid files unless the requested change requires editing or removing them.
- Do not claim Desktop render compatibility without successful Desktop/Fabric/open validation.

### PBIR-Legacy Compatibility Structure

Use only when repairing or maintaining an existing PBIR-Legacy report, when a Desktop-compatible legacy template is explicitly supplied, or when the user accepts draft compatibility work:

```text
<project>.Report/
  definition.pbir
  report.json
```

Rules:

- `definition.pbir` uses version `1.0`.
- `report.json` is root-level and contains `sections[].visualContainers[]`.
- Root `report.json` does not declare a public schema; validate it structurally.
- Top-level stringified `config` must include Desktop-compatible theme metadata for Desktop-targeted reports.
- Record that Microsoft documents PBIR, not PBIR-Legacy `report.json`, as the externally editable report format.

## BUILD_MANIFEST.md

The manifest must include:

Build identity:

- project name
- project path or version folder
- build timestamp
- status label: `DRAFT`, `VALIDATED`, or `DESKTOP_VERIFIED`
- official Microsoft docs review date and links used

Format choices:

- semantic model format
- report format
- `definition.pbir` version
- report storage path: PBIR folder `definition/` or PBIR-Legacy root `report.json`
- Desktop target version, if known

Source:

- source mode
- source path/endpoint classification with no secrets
- Power Query functions used
- credential/privacy prompts expected on first open
- privacy level assumptions and cross-source merge risk

Assumptions:

- data grain
- audience
- fiscal calendar
- currency model
- RLS requirement
- refresh cadence
- capacity
- target pages

Tooling:

- Power BI lint script version/path
- JSON schema validator and version
- PBIR schema URLs and cached paths
- TMDL/TOM validator and version
- DAX validator and version
- BPA engine and version
- Power BI Desktop version, if used
- loader/open-validation method, if used

Data:

- synthetic, user-provided, connected live, or transformed
- row counts
- date ranges
- orphan key results
- known data limitations

Model:

- table count
- relationship count
- measure count
- named expression count and query group count, if used
- calculation group count
- high-cardinality visible columns
- estimated size

Report:

- page list
- visual count by page
- slicer sync groups
- visual types used
- custom visuals and required assets/licensing, if any
- PBIR naming, page binding, bookmark, and active page validation notes
- accessibility notes
- report storage validation notes

Validation:

- Power BI lint summary
- schema validation summary
- TMDL validation summary
- DAX validation summary
- BPA summary
- report reference validation summary
- layout validation summary
- privacy scan summary
- Desktop/Open validation summary
- Desktop render validation summary: model-only load, pages visible, visuals visible, or not run

Known limitations:

- unavailable validators
- warnings
- assumptions requiring review
- expected first-open prompts in Power BI Desktop
- Fabric Git constraints and `.platform` logicalId handling, if targeting Fabric Git
- user actions needed

Next steps:

- Desktop render check
- RLS testing
- accessibility review
- refresh setup
- credential configuration
- publishing guidance

## First-Open Prompts

List expected prompts in the manifest:

- privacy levels
- file access
- credentials
- native query prompts
- map/geocoding prompts
- uncertified custom visual prompts

## Completion Report Contract

Report:

- final status label
- output folder or edited project path
- data source mode and source classification
- report format and storage path
- row counts
- table, relationship, and measure counts
- page and visual counts
- validation pass/fail/not-run counts
- BPA warning counts
- privacy finding counts
- Desktop/Open validation result
- known limitations
- actionable next steps
