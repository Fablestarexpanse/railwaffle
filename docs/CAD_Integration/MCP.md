# RailWaffle over MCP

After preparing the Windows checkout, register RailWaffle as a **stdio** server in your MCP client. Use your checkout and project paths. The client must support the legacy MCP initialization handshake. [Windows setup](../INSTALL_WINDOWS.md) · [MCP lifecycle](https://modelcontextprotocol.io/specification/2025-06-18/basic/lifecycle) · [MCP stdio transport](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports)

```json
{
  "command": "C:\\path\\to\\railwaffle\\core\\.venv\\Scripts\\rw.exe",
  "args": ["mcp"],
  "env": {
    "RW_PROJECT_ROOT": "C:\\path\\to\\your\\RailWaffle-project",
    "SOLIDCRAFT_CLI": "C:\\path\\to\\solidcraft-cli.exe"
  }
}
```

`SOLIDCRAFT_CLI` is optional when `solidcraft-cli` is already on `PATH`. RailWaffle offers MCP versions `2025-06-18` and `2025-11-25` and advertises its tool schemas through `tools/list`. Successful results use `structuredContent.result` and include the same data as JSON text. The tool set covers scale and printer lookup, track generation, manufacturing planning, catalog and geometry lookup, STEP exchange, and repeat orders. [MCP tool protocol](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)

## Edit and return a saved track

1. Call `rw.catalog.list` and `rw.catalog.geometry` to select the original revision and its verified package. Call `rw.cad.export_catalog_step` with the asset, revision, package, and an output folder in the project.
2. Pass the returned path as `step_path` to `rw.cad.solidcraft_to_native`, with a project-local `out_dir`. Open the resulting `.sc` file in SolidCraft and save your edits inside the project.
3. Pass the edited `.sc` path as `design_path` to `rw.cad.solidcraft_to_step`, with a project-local `out_dir`. Select the returned STEP as `step_path` in `rw.cad.review_return`. Review its geometry, connection and flat-support results.
4. To allow saving through MCP, launch the server with `["mcp", "--allow-catalog-writes"]`. Call `rw.cad.import_return` with the same source and STEP, plus the `review_id` from the reviewed report. Saving a return with changed end zones also requires `acknowledge_connection_changes: true`. You can save the return in the Workshop with the default MCP settings.
5. Pass the new revision explicitly in `items`, for example `[{"asset_id":"<asset-id>","revision":2,"quantity":1}]`. Call `rw.catalog.plan_order` with those items, a printer object such as `{"id":"db:bambu-lab-a1-mini"}`, and a material such as `"PLA"`. Use the returned `order_id` with the same inputs and a project-local `out_dir` to call `rw.catalog.export_order`.

The server can write project files for handoff and delivery. The optional catalog write flag enables saving a reviewed return. Production approval remains in the Workshop. MCP has no printer control.

## Supported SolidCraft workflow

SolidCraft 0.47.0 negotiated MCP `2025-06-18` in the live test. RailWaffle launches its headless local executable, reads the advertised schemas and validates each transfer call. It stages a copy of the input and writes a new verified single-solid file. STEP input keeps the Z-up orientation. The same transfer operations are available through `rw rpc` as `cad.solidcraft_to_native` and `cad.solidcraft_to_step`.

The tested exchange covers a single closed solid and returns a whole-track package with zero manufacturing seams. RailWaffle uses the return review to determine if the geometry qualifies for flat printing. The manual STEP workflow remains available when SolidCraft MCP cannot connect or when the CAD edit was made elsewhere. [STEP handoff and return](STEP_HANDOFF.md) · [M4 acceptance](../Milestones/M4.md)
