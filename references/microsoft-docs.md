# Official Microsoft References

Last reviewed: 2026-05-20.

Use these official Microsoft sources before changing file contracts, schema URLs, report format defaults, or Power Query connector patterns. If the user asks for current/latest compatibility or a Desktop version behaves differently, recheck these links first.

## Project And File Format

- Power BI Desktop projects overview: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview
  - PBIP saves report and semantic model definitions as text files.
  - `.pbip` points to a report folder.
  - Project files should be saved as UTF-8 without BOM.
  - External edits require restarting Power BI Desktop.
  - Some legacy files, including report `report.json`, are not externally supported during preview.
- Project report folder: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report
  - `definition.pbir` is required.
  - `definition.pbir` version `1.0` stores the report as PBIR-Legacy `report.json`.
  - `definition.pbir` version `4.0+` can store PBIR-Legacy `report.json` or PBIR `definition\`.
  - PBIR-Legacy `report.json` does not support external editing.
  - PBIR stores report metadata under `definition\` with `report.json`, `version.json`, `pages\pages.json`, per-page `page.json`, and per-visual `visual.json`.
  - PBIR JSON files include public schema URLs.
- Enhanced report format PBIR: https://learn.microsoft.com/en-us/power-bi/developer/embedded/projects-enhanced-report-format
  - PBIR is the source-control-friendly report format for PBIP.
  - PBIR uses formatted JSON and separate files for report, pages, visuals, bookmarks, and related metadata.
  - PBIR supports modifications from non-Power BI applications when files obey schemas.
  - PBIR is in preview as of the last review date; recheck before treating it as GA/default.
- Project semantic model folder: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset
  - `definition.pbism` is required.
  - `definition.pbism` version `4.0+` supports TMDL in the `definition\` folder.
  - TMDL files are externally editable, but invalid edits surface as Power BI Desktop open errors.
  - `cache.abf`, local settings, and unfinished Power Query edits need source-control exclusions or careful handling.
- TMDL overview: https://learn.microsoft.com/en-us/analysis-services/tmdl/tmdl-overview
  - TMDL is a text syntax for tabular models.
  - TMDL maps to TOM objects and is optimized for readability and source control.
- TMDL view in Power BI Desktop: https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-tmdl-view
  - Power BI Desktop exposes semantic model metadata as TMDL for scripting, review, and external edits.

## JSON Schemas

- Microsoft JSON schemas repository: https://github.com/microsoft/json-schemas
- PBIP schema URL pattern: `https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json`
- Semantic model definition properties schema pattern: `https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json`
- Report definition properties schema pattern: `https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json`
- PBIR report file schemas are declared inside each PBIR JSON file. Validate against the exact `$schema` URL in the file rather than hard-coding one schema version.

## Power Query M Source Patterns

- Power Query M reference: https://learn.microsoft.com/en-us/powerquery-m/
- `File.Contents`: https://learn.microsoft.com/en-us/powerquery-m/file-contents
  - Reads a local file path as binary.
- `Csv.Document`: https://learn.microsoft.com/en-us/powerquery-m/csv-document
  - Converts CSV content into a table.
- `Excel.Workbook`: https://learn.microsoft.com/en-us/powerquery-m/excel-workbook
  - Reads Excel workbook binary content; prefer `Table.PromoteHeaders` instead of culture-sensitive header promotion options.
- `Json.Document`: https://learn.microsoft.com/en-us/powerquery-m/json-document
  - Parses JSON text or binary.
- `Web.Contents`: https://learn.microsoft.com/en-us/powerquery-m/web-contents
  - Reads web content.
  - Prefer `RelativePath` and `Query` options for stable URL construction.
  - Use `ApiKeyName` for API key parameter names only; never embed key values in M.
- `Folder.Files`: https://learn.microsoft.com/en-us/powerquery-m/folder-files
  - Reads files from a folder into a table.

## Recheck Triggers

Reopen the official docs before finalizing when:

- Power BI Desktop release changed.
- The user targets Fabric Git, REST APIs, or Desktop preview features.
- The report format choice is PBIR versus PBIR-Legacy.
- A schema URL in an artifact differs from the skill references.
- Desktop throws a render or open error.
- The source connector pattern requires credentials, privacy levels, custom connectors, DirectQuery, incremental refresh, or Fabric-only behavior.
