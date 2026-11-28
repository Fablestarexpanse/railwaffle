# Getting Started

Run the Track Workshop from a repository checkout. The commands below launch the development build.

## Prerequisites

- Windows 11 (primary platform).
- Python 3.12, managed with [uv](https://docs.astral.sh/uv/).
- Node.js with npm. Vite requires Node 20.19 or later in the 20.x series, or Node 22.12 or later.
- Rust toolchain (cargo, rustc) with the MSVC C++ build tools.
- Microsoft Edge WebView2 runtime (required by Tauri on Windows).
- Optional: Bambu Studio, whose installed printer profiles are read at runtime to fit parts to a build plate. Profiles are never copied into the repository.

## Run the desktop app

From the repository root, run:

```powershell
cd core
uv sync --locked
cd ../apps/desktop
npm ci
npm run tauri dev
```

The default export directory is under `Documents/RailWaffle`. Set `RW_PROJECT_ROOT` before launch to use a different project folder. See `apps/desktop/README.md` for the browser workflow.
