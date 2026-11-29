# Download and run RailWaffle on Windows

RailWaffle currently runs from a source checkout on Windows 11. The first startup downloads locked Python and desktop dependencies and builds the Tauri app. It needs internet access during setup. Track generation and export run locally.

## Install the prerequisites once

- Install Git for Windows if you want to use `upgrade.bat`. [Git for Windows](https://git-scm.com/install/windows)
- Install a supported Node.js LTS with npm. The desktop build accepts Node 20.19 or later in the 20.x series, or Node 22.12 or later. [Node.js downloads](https://nodejs.org/en/download)
- Install `uv`. It can download Python 3.12 when `startup.bat` prepares the core. [uv installation](https://docs.astral.sh/uv/getting-started/installation/)
- Install stable Rust through `rustup`, the MSVC C++ build tools with the Desktop development with C++ workload, and Microsoft Edge WebView2 Runtime if it is missing. Follow the Windows section for the MSVC toolchain. [Tauri Windows prerequisites](https://v2.tauri.app/start/prerequisites/)

Open a fresh terminal after installation so the commands are on `PATH`.

## Get RailWaffle

For future upgrades, clone the repository into a folder you own:

```powershell
git clone https://github.com/Fablestarexpanse/railwaffle.git
cd railwaffle
.\startup.bat
```

You can also choose **Code → Download ZIP** on the repository page, extract the whole archive to a writable folder, and double-click `startup.bat` there. [RailWaffle repository](https://github.com/Fablestarexpanse/railwaffle)

The first build can take several minutes. Keep the startup console open while the Workshop is running. To use a different folder for exports and saved printer profiles, set `RW_PROJECT_ROOT` before startup. The default is `Documents\RailWaffle` in your user profile. Bambu Studio is optional for printer-profile import and is one option for opening the exported STL files.

## Optional SolidCraft setup

For independent STEP measurements, install SolidCraft separately. Add the folder containing `solidcraft-cli.exe` to `PATH` or set `SOLIDCRAFT_CLI` to the absolute path of that executable before running `startup.bat`. Open a fresh terminal after changing `PATH`. The tested release is SolidCraft 0.47.0. RailWaffle can export STEP using its built-in verification when the optional reader is unavailable. [STEP handoff guide](CAD_Integration/STEP_HANDOFF.md)

For a local MCP client, run `startup.bat --prepare` to install the locked core and register the resulting `core\.venv\Scripts\rw.exe` executable with argument `mcp`. [MCP setup and walkthrough](CAD_Integration/MCP.md)

## Upgrade

Close RailWaffle first. In a Git clone, double-click `upgrade.bat`. It will stop if the checkout has local changes or its branch cannot fast-forward. Once it finishes, open `startup.bat` again. The update refreshes the locked dependencies and leaves exports and saved printers in your project folder.

For a ZIP download, download the newer source ZIP and extract it into a new folder. Start RailWaffle from that folder. If you set `RW_PROJECT_ROOT` before, point it to the same project folder again.

If setup fails, read the failing command in the console. `startup.bat --prepare` refreshes the dependencies without opening the app.

The Workshop uses local port `1420`. If startup reports that the port is in use, close the previous RailWaffle window and its startup console before retrying.
