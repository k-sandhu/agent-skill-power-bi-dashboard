# Official Microsoft References

Last reviewed: 2026-06-03.

Use these official Microsoft sources before changing file contracts, schema URLs, report format defaults, or Power Query connector patterns. If the user asks for current/latest compatibility or a Desktop version behaves differently, recheck these links first.

## Project And File Format

- Power BI Desktop projects overview: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview
  - PBIP saves report and semantic model definitions as text files.
  - `.pbip` points to a report folder.
  - Project files should be saved as UTF-8 without BOM.
  - External edits require restarting Power BI Desktop.
  - Some legacy files, including report `report.json`, are not externally supported during preview.
  - Automatic date tables should not be changed externally; new datetime columns do not auto-create local date tables outside Desktop.
  - Composite/Direct Lake synced-object customizations require `changedProperties` and `PBI_RemovedChildren` markers to persist through source synchronization.
  - External expression edits can be overwritten by `.pbi/unappliedChanges.json`.
  - Windows/Desktop project paths can hit the default 260-character path limit; short project roots are recommended.
  - Saving PBIP directly to OneDrive or SharePoint is not supported; synced folders can cause failed Desktop saves.
  - Report linguistic schema/page synonyms, Power BI Report Server optimized Desktop, RLS role members via Fabric REST API, and incremental refresh partitions via Fabric REST API are not supported.
  - Rechecked 2026-06-03 while broadening skill coverage from file generation to report lifecycle.
- Project report folder: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report
  - Rechecked 2026-05-27 after Desktop May 2026 report-render triage.
  - `definition.pbir` is required.
  - `definition.pbir` version `1.0` stores the report as PBIR-Legacy `report.json`.
  - `definition.pbir` version `4.0+` can store PBIR-Legacy `report.json` or PBIR `definition\`.
  - PBIR-Legacy `report.json` does not support external editing.
  - PBIR stores report metadata under `definition\` with `report.json`, `version.json`, `pages\pages.json`, per-page `page.json`, and per-visual `visual.json`.
  - PBIR JSON files include public schema URLs.
  - PBIR blocking errors include invalid schema or missing required properties; nonblocking errors such as invalid `activePageName` can be automatically fixed by Desktop.
  - Renamed page/visual folders are ignored when names do not comply with PBIR naming conventions.
  - Copied pages can fail when `pageBinding.name` values are not unique.
  - Bookmarks capture page state and invalid copied bookmark references can be deleted on save.
  - Visual filters, slicer selections, bookmarks, matrix widths, and series formatting can persist data values in report metadata.
  - PBIR is preview; large reports over 500 files can have authoring performance issues.
  - PBIR service limits include 1,000 pages, 1,000 visuals per page, 1,000 resource package files, 300 MB resource packages, and 300 MB report files.
- Enhanced report format PBIR: https://learn.microsoft.com/en-us/power-bi/developer/embedded/projects-enhanced-report-format
  - PBIR is the source-control-friendly report format for PBIP.
  - PBIR uses formatted JSON and separate files for report, pages, visuals, bookmarks, and related metadata.
  - PBIR supports modifications from non-Power BI applications when files obey schemas.
  - PBIR is in preview as of the last review date; recheck before treating it as GA/default.
  - As of the 2026-06-03 recheck, Microsoft states PBIR is source-control-friendly, PBIR/TMDL are the report/model formats for PBIP, and PBIR is expected to become the default at GA.
- Project semantic model folder: https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset
  - `definition.pbism` is required.
  - `definition.pbism` version `4.0+` supports TMDL in the `definition\` folder.
  - TMDL files are externally editable, but invalid edits surface as Power BI Desktop open errors.
  - `cache.abf`, local settings, and unfinished Power Query edits need source-control exclusions or careful handling.
  - `.pbi/cache.abf` can cause Desktop to load cached data and overwrite project model definition metadata.
  - `.pbi/unappliedChanges.json` can overwrite externally edited Power Query expressions when applied.
- TMDL overview: https://learn.microsoft.com/en-us/analysis-services/tmdl/tmdl-overview
  - TMDL is a text syntax for tabular models.
  - TMDL maps to TOM objects and is optimized for readability and source control.
  - TMDL folder projects can include root files for `expressions.tmdl`, `dataSources.tmdl`, `functions.tmdl`, and query groups in addition to tables, model, database, and relationships.
  - Model direct-child objects include shared expressions and query groups; named object references must resolve during deserialization.
- TMDL view in Power BI Desktop: https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-tmdl-view
  - Power BI Desktop exposes semantic model metadata as TMDL for scripting, review, and external edits.
- TMDL how-to: https://learn.microsoft.com/en-us/analysis-services/tmdl/tmdl-how-to
  - Use `TmdlSerializer.DeserializeDatabaseFromFolder` or equivalent tooling for validation.
  - TMDL format errors and serialization errors include document path, line number, and line text.
- TOM `NamedExpression.QueryGroup`: https://learn.microsoft.com/en-us/dotnet/api/microsoft.analysisservices.tabular.namedexpression.querygroup
  - Named expressions can reference a `QueryGroup` object; missing query group targets surface as TMDL database deserialization resolution errors.

## Fabric Git And API

- Git integration process: https://learn.microsoft.com/en-us/fabric/cicd/git-integration/git-integration-process
  - Fabric Git path limit is 250 characters; max file size is 25 MB; folder depth is maintained up to 10 levels.
  - Unsupported items are ignored; duplicate names can fail update, commit, or undo.
  - Commit to Git can delete files inside item folders that are not part of the item definition.
  - Fabric service can rewrite line endings to LF and can produce semantically insignificant diffs after manual definition edits.
- Git source code format: https://learn.microsoft.com/en-us/fabric/cicd/git-integration/source-code-format
  - Item directories use `.platform` or legacy `item.metadata.json` plus `item.config.json`, not both.
  - `.platform.config.logicalId` is required for Git identity and must not be changed except when intentionally copying an item to create a new one.
- Fabric report definition: https://learn.microsoft.com/en-us/rest/api/fabric/articles/item-management/definitions/report-definition
  - `definition.pbir` can use `byPath` for local semantic model folders or `byConnection` with `semanticmodelid` for service reports.
  - Report schema versions differ: for example, report schema `1.0.0` examples use string `reportVersionAtImport`, while report schema `3.1.0` examples use an object with `visual`, `report`, and `page`.
  - `publicCustomVisuals` names are used by `visual.visualType`; declared custom visuals require matching report assets and governance/licensing review.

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
- Privacy levels: https://learn.microsoft.com/en-us/power-query/privacy-levels
  - Combining sources across privacy levels can raise blocking privacy prompts/errors.
  - Ignoring privacy levels can leak data and is not honored for semantic models in the Power BI service.

## Model Design

- Model relationships: https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-relationships-understand
  - Bidirectional relationships can introduce ambiguous filter paths; Power BI can return an ambiguous path error.
  - Limited relationships occur with many-to-many or cross source-group relationships and have DAX/RLS restrictions.
- Star schema guidance: https://learn.microsoft.com/en-us/power-bi/guidance/star-schema
  - Prefer star schema, separate facts and dimensions, and role-playing dimensions when one date dimension would require multiple active date roles.
- Bidirectional relationship guidance: https://learn.microsoft.com/en-us/power-bi/guidance/relationships-bidirectional-filtering
  - Minimize bidirectional relationships; they can harm performance and create confusing report experiences.

## Report Lifecycle, UX, Accessibility, And Performance

- Power BI implementation planning: https://learn.microsoft.com/en-us/power-bi/guidance/powerbi-implementation-planning-introduction
  - Report work should be anchored in usage scenarios, content lifecycle management, security, distribution/sharing, gateways, auditing, monitoring, and adoption considerations.
  - Rechecked 2026-06-03 to ensure the skill covers more than file generation.
- Design Power BI reports for accessibility: https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-accessibility-creating-reports
  - Authors are responsible for configurable accessibility features such as alt text, tab order, titles and labels, markers, and report themes.
  - Alt text should be set for meaningful visuals, and dynamic alt text can be used when the underlying data changes.
- Optimization guide for Power BI: https://learn.microsoft.com/en-us/power-bi/guidance/power-bi-optimization
  - Optimization spans data sources, data model, visualizations/reports, and the environment such as capacity, gateways, and network.
  - Semantic model design underpins the reporting experience; names and descriptions help report authors and consumers use the model correctly.

## Recheck Triggers

Reopen the official docs before finalizing when:

- Power BI Desktop release changed.
- The user targets Fabric Git, REST APIs, or Desktop preview features.
- The report format choice is PBIR versus PBIR-Legacy.
- A schema URL in an artifact differs from the skill references.
- Desktop throws a render or open error.
- The source connector pattern requires credentials, privacy levels, custom connectors, DirectQuery, incremental refresh, or Fabric-only behavior.
- The project will be deployed through Fabric Git or Fabric REST APIs.
- The build uses Direct Lake, composite models, custom visuals, bookmarks, page tooltips, drillthrough, report-level measures, copied PBIR pages/visuals, deployment pipelines, Fabric Git, gateway refresh, RLS, sensitivity labels, or production app distribution.
