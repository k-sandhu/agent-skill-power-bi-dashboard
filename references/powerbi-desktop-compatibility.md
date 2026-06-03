# Power BI Desktop Compatibility

Use this reference whenever the target is local Power BI Desktop, when choosing report storage, or when debugging Desktop load/render errors.

## Contents

- Current Microsoft Guidance
- Format Selection
- PBIR Folder Structure
- PBIR-Legacy Compatibility Structure
- Legacy Visual Container Skeleton
- Desktop-Compatible TMDL Notes
- Desktop Runtime Validation
- Error Triage
- Validation Rule

## Current Microsoft Guidance

As of the last skill review date, Microsoft documents:

- Power BI Projects (PBIP) are preview.
- PBIR is the source-control-friendly enhanced report format for externally editable reports.
- TMDL is the source-control-friendly semantic model format.
- PBIR-Legacy `report.json` is required for `definition.pbir` version `1.0`, but Microsoft does not document it as the modern externally editable report format.
- PBIR `definition\` is required when saving reports in enhanced metadata format.

Recheck `references/microsoft-docs.md` before relying on these defaults for a new Desktop release.

Observed compatibility caution:

- Power BI Desktop May 2026 has been observed failing to hydrate at least one directly authored PBIR folder report with `definition.pbir` version `4.0`, even after semantic model load, by looking for legacy `sections[].visualContainers[]`. Direct-authored PBIR folder metadata can pass schema/static lint and still fail Desktop render. Treat directly authored PBIR folder reports as Desktop-render-risk until a Desktop/Fabric-created PBIR baseline or open validation proves pages and visuals render.

## Format Selection

Preferred:

- Semantic model: TMDL.
- Report: PBIR folder format from a Desktop/Fabric-created PBIR project or template.
- `definition.pbir` version: `4.0+`.

Compatibility path:

- Report: PBIR-Legacy root `report.json`.
- `definition.pbir` version: `1.0`.
- Use for existing legacy projects, repair, or explicit draft compatibility work.

Do not claim Desktop render compatibility for directly authored report metadata until Desktop, Fabric, or an equivalent loader proves pages and visuals render.

## PBIR Folder Structure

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

`definition.pbir` example:

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
  "version": "4.0",
  "datasetReference": {
    "byPath": {
      "path": "../<project>.SemanticModel"
    }
  }
}
```

PBIR files must validate against their own `$schema` declarations.

If `definition/report.json` contains `reportVersionAtImport`, it must be a string such as `"5.68"` when the declared schema requires that type. Do not serialize it as an object copied from unrelated report metadata.

Schema versions can change field shapes. For example, Microsoft examples show report schema `1.0.0` using a string `reportVersionAtImport`, while newer Fabric report definition examples show report schema `3.1.0` using an object with `visual`, `report`, and `page`. Always validate against the exact `$schema` declared by the file instead of copying a shape across schema versions.

## PBIR-Legacy Compatibility Structure

```text
<project>.Report/
  definition.pbir
  report.json
```

`definition.pbir`:

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
  "version": "1.0",
  "datasetReference": {
    "byPath": {
      "path": "../<project>.SemanticModel"
    }
  }
}
```

Minimal Desktop-compatible legacy `report.json` shape:

```json
{
  "config": "{\"version\":\"5.68\",\"themeCollection\":{\"baseTheme\":{\"name\":\"CY25SU12\",\"version\":{\"visual\":\"2.5.0\",\"page\":\"2.3.0\",\"report\":\"3.1.0\"},\"type\":2}},\"activeSectionIndex\":0,\"defaultDrillFilterOtherVisuals\":true,\"settings\":{\"useNewFilterPaneExperience\":true,\"allowChangeFilterTypes\":true,\"useStylableVisualContainerHeader\":true,\"exportDataMode\":1,\"useDefaultAggregateDisplayName\":true,\"useEnhancedTooltips\":true}}",
  "layoutOptimization": 0,
  "resourcePackages": [
    {
      "resourcePackage": {
        "disabled": false,
        "items": [
          {
            "name": "CY25SU12",
            "path": "BaseThemes/CY25SU12.json",
            "type": 202
          }
        ],
        "name": "SharedResources",
        "type": 2
      }
    }
  ],
  "sections": [
    {
      "config": "{}",
      "displayName": "Overview",
      "displayOption": 1,
      "filters": "[]",
      "height": 720,
      "name": "ReportSectionOverview",
      "visualContainers": [],
      "width": 1280
    }
  ]
}
```

The exact base theme name/version can vary by Desktop release. Prefer theme metadata from a Desktop-created project using the same Desktop version.

## Legacy Visual Container Skeleton

Each entry in `sections[].visualContainers[]` must include:

```json
{
  "config": "{\"name\":\"...\",\"layouts\":[...],\"singleVisual\":{...}}",
  "filters": "[]",
  "height": 300,
  "width": 500,
  "x": 24,
  "y": 80,
  "z": 1
}
```

The stringified `config` JSON should include:

- `name`
- `layouts[0].position`
- `singleVisual.visualType`
- `singleVisual.projections`
- `singleVisual.prototypeQuery`

Use known native visual type strings from Desktop-generated files or proven fixtures.

## Desktop-Compatible TMDL Notes

For local Desktop drafts, emit a conservative TMDL subset:

- Do not emit relationship `cardinality:`.
- Do not emit culture `contentType:`.
- Do not emit direct table-level `description:` unless loader validation proves support.
- Keep rich descriptions and synonyms in manifest or supported metadata when Desktop rejects them in TMDL.
- For generated measure TMDL, prefer a single-line DAX expression after `measure <name> =`. Multi-line generated expressions can deserialize incorrectly if metadata lines are interpreted as part of the DAX expression; use a real serializer or Desktop-generated fixture before relying on multi-line forms.

## Desktop Runtime Validation

Desktop verification has multiple layers. Passing one does not prove the others:

- Static PBIP/PBIR/TMDL lint proves file shape only.
- Desktop open proves the artifact can be loaded.
- Refresh/load and row counts prove imported data is present.
- Live DAX execution proves measures parse and run against the loaded model.
- Report screenshots prove the canvas renders visible pages and visuals.

For local Desktop models, prefer this sequence:

1. Open the exact deliverable `.pbip`, `.pbir`, or `.pbix` in Power BI Desktop.
2. Discover the newest local Analysis Services workspace for the target Desktop process, including `msmdsrv.port.txt`.
3. Use TOM `RequestRefresh(Full)` for refresh/admin operations when TOM is available. Modern Desktop tabular metadata models can reject XMLA `ProcessFull` with storage-engine metadata errors.
4. Use ADOMD or equivalent query tooling for row counts and DAX smoke queries such as `EVALUATE ROW("Value", [Measure])`.
5. Query DMV/TOM measure metadata and fail if live expressions contain `formatString:`, `displayFolder:`, `description:`, or `SYNTAXERROR`.
6. Capture the report canvas by the target Power BI Desktop process/window handle. Foreground or primary-screen capture is fallback evidence only.

If the environment lacks .NET SDK, NuGet CLI, Tabular Editor, or pbi-tools, try installed Power BI/TOM DLLs first, then a temporary NuGet download of `Microsoft.AnalysisServices.retail.amd64` when network access and policy allow it. Record the exact method and version in the manifest.

## Error Triage

| Desktop error | Likely cause | Required remediation |
|---|---|---|
| Schema says `reportVersionAtImport` must be a string | PBIR `definition/report.json` emitted object metadata where the declared schema expects a string | Change the field to a schema-valid string such as `"5.68"` or regenerate from a Desktop/Fabric baseline that matches the schema |
| Page or visual disappears after renaming/copying folders | PBIR object folder names do not comply with naming conventions or no longer match JSON `name` fields/references | Restore compliant names and exact folder/JSON identity alignment; preserve Desktop-generated names when editing existing reports |
| `Values for the 'pageBinding.name' property must be unique` | Copied pages, drillthrough, or tooltip metadata reused the same page binding name | Assign unique pageBinding names and validate copied references |
| Bookmark state disappears after copying | Copied bookmark references point to pages/visuals that do not exist in the target report | Copy dependent pages/visuals too, or remove/repair invalid bookmark references before Desktop save |
| Desktop ignores external changes until restart | Desktop does not watch project files edited by external tools | Restart Desktop before judging whether external edits loaded |
| External M edits disappear | `.pbi/unappliedChanges.json` existed and was applied, overwriting semantic model query metadata | Inspect or remove stale unapplied changes before external edits; document the risk in manifest |
| `M Engine error: Token ',' expected.` | Generated Power Query M has malformed list/index/function-call syntax, often around double braces, row indexing, `Table.SelectColumns`, `Table.TransformColumnTypes`, or `Table.ExpandTableColumn` | Fix the generated M, run static M lint, then prove refresh through Desktop/TOM |
| Cards show `(Blank)` or Desktop warns tables have incomplete/no data | Model metadata loaded but imported data was not refreshed or has zero rows | Refresh via TOM where possible, then run row-count queries against key fact and dimension tables |
| XMLA `ProcessFull` returns a storage-engine metadata error | The Desktop model uses modern tabular metadata that should be refreshed through Tabular APIs | Use TOM `RequestRefresh(Full)` for refresh/admin operations and ADOMD for queries |
| Measure returns `SYNTAXERROR` or DMV expression contains `formatString:` | TMDL measure expression serialization polluted the DAX expression with metadata lines | Re-serialize measures with Desktop-safe single-line DAX or a real TMDL serializer, then rerun live DAX smoke |
| `Unsupported property - cardinality` | Relationship TMDL includes unsupported property | Remove `cardinality:` from `relationships.tmdl` |
| `Unsupported property - contentType` | Culture TMDL includes unsupported property | Remove `contentType:` or omit culture file |
| `Unsupported property - description` | TMDL description emitted in unsupported context | Remove direct unsupported description properties |
| `Property QueryGroup of object "expression <name>" refers to an object which cannot be found` | Direct-authored TMDL assigned a named expression or partition to a missing query group | Define the matching `queryGroup` object or remove `queryGroup:` from the generated expression/partition |
| `The '<name>' measure cannot be created because a column with the same name already exists` / `PFE_XL_MEASURE_COLUMN_ALREADY_EXIST` | The model contains a measure whose name collides with a column name, such as both column `ValueA` and measure `ValueA` | Rename the measure to a descriptive name such as `Value A Total` and update DAX and visual references |
| `Cannot read properties of undefined (reading 'customTheme')` | Missing or incomplete report theme metadata | Repair `themeCollection` and resource package metadata; prefer metadata from Desktop-created project |
| `Cannot read properties of undefined (reading 'visualContainers')` | Report storage mode and report shape mismatch, or Desktop cannot hydrate directly authored PBIR folder metadata | Verify `definition.pbir` version and actual files. For modern PBIR, use a Desktop/Fabric-created PBIR baseline. For compatibility repair, switch to PBIR-Legacy `definition.pbir` version `1.0` with root `report.json` containing `sections[].visualContainers[]` |
| Data loads but no report pages appear | Report layer ignored or wrong report storage mode | Check `definition.pbir` version, `definition/` versus root `report.json`, page order, and opened project path |
| Save/open errors from long paths or synced folders | PBIP folder/file paths exceed default Windows/Desktop limits, or project is saved directly in OneDrive/SharePoint | Use a short local output root and avoid direct OneDrive/SharePoint Desktop save targets |

## Validation Rule

Never promote a build to `DESKTOP_VERIFIED` unless Desktop or an equivalent supported loader proves:

- the semantic model loads,
- imported data is refreshed or proven loaded,
- expected key table row counts are present,
- live DAX smoke tests pass where execution tooling is available,
- at least one report page is visible,
- at least one visual renders,
- screenshot evidence is bound to the target process/window or clearly labeled as fallback,
- no blocking Desktop error appears.

A model-only load is not Desktop report validation.
