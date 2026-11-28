# RailWaffle desktop

From this directory, run `npm ci` and `npm run tauri dev` with Rust, Node.js, and `uv` on `PATH`. The native app starts the Python core on the first RPC call. Set `RW_CORE_DIR` to point to another checkout of `core`.

For browser development, run `uv run rw rpc --http 8765` from `core`. Run `npm run dev` here and open `http://localhost:1420` so the browser has the origin allowed by the core.

Run the frontend build with `npm run build` and the relay tests with `cargo test --manifest-path src-tauri/Cargo.toml`.
