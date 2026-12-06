---
applyTo: "**"
---

# Container Environment Rules (`code-server`)

You are running inside a `code-server` Docker container (`code-server` itself listens on internal port `18080`, mapped to `http://localhost:8080` on the host).

- **Ports**: `8080`, `8081`, `3000`, and `5173` are free for your apps. Never bind or kill port `18080`.
- **Workspace & Host Sync**: `/home/coder/workspace` is fast container-local `ext4` storage; `/home/coder/shared` is the host-shared folder (`./shared`). Run `sync-to-host` when asked to export workspace files to the host (excludes `node_modules/`, `target/`, `build/`, `dist/`).
- **Backend APIs / Static Apps** → `http://localhost:8080/proxy/<port>/` (`code-server` strips `/proxy/<port>`).
- **Frontend → Backend API Calls**: In React/SPA code (`fetch` / `axios`), **never** call `http://localhost:8080/<path>` (that hits `code-server` and returns `Not found.`). Always use `/proxy/<backend-port>/<path>` (e.g. `fetch('/proxy/8080/id')` or `baseURL: '/proxy/8080'`).
- **SPAs (Vite / React / Next.js)** → `http://localhost:8080/absproxy/<port>/` (`code-server` preserves `/absproxy/<port>`):
  - **Vite**: set `base: '/absproxy/5173/'` in `vite.config.*`.
  - **Next.js**: set `basePath: '/absproxy/3000'` in `next.config.*`.
  - **Create React App (`react-scripts`)**: set `PUBLIC_URL=/absproxy/3000`, `WDS_SOCKET_PATH=/absproxy/3000/ws`, and `WDS_SOCKET_PORT=8080` (e.g. in `.env` or the `start` script), and `basename="/absproxy/3000"` on `<BrowserRouter>` if using `react-router-dom`.
- **Java / Maven**: Eclipse Temurin JDK 25 and Maven 3.9.9 are pre-installed; use `<maven.compiler.release>25</maven.compiler.release>` and non-interactive `mvn -B`.
- **Preview URLs for the User**: Always print **`http://localhost:8080/...`** (host port `8080`), never internal port `18080`—and for React/SPAs always print **`http://localhost:8080/absproxy/<port>/`** (not `/proxy/<port>/`).
- **Starting & Restarting Dev Servers**:
  - **Never** run long-lived servers (`npm start`, `npm run dev`, `vite`, `mvn spring-boot:run`, `uvicorn`, etc.) with `mode: "sync"`—that blocks `run_in_terminal` forever. Start them **once** in `mode: "async"` or detached with `nohup ... > /tmp/dev.log 2>&1 < /dev/null &` (never pipe through `tee` in the background).
  - **Always** use `mode: "sync"` for short checks (`lsof`, `tail`, `curl`, `ps`, `npm run build`). Never run `sleep 60` or log checks in `async` mode, and **never** poll `get_terminal_output` in a tight loop while a server compiles.
  - If you need a server port ready before the next step (e.g. `curl` or Playwright), wait in **one** `sync` command: `for i in $(seq 1 36); do ss -tln | grep -q :<port> && break; sleep 5; done` (returns immediately once listening). If a server log is quiet, check `ps -C node,java,python3 -o pid,stat,etime,pcpu,args` to confirm it is still compiling/loading before assuming it is stuck or editing files.
  - To debug frontend compile/build errors, run `npm run build` in `mode: "sync"` first instead of repeatedly restarting `npm start`.
  - Before starting a server, check if the port is already in use (`lsof -ti :<port>`). If it is already serving and you only edited source files, rely on HMR instead of restarting.
  - If a restart is required, free the port with `lsof -ti :<port> | xargs -r kill` (never `sudo fuser`, which is not installed; never touch port `18080`). For Vite, set `server: { strictPort: true }` so it does not silently switch ports.
- **Progress & Failure Guardrails**:
  - Before each tool batch, print a 1-line status update (what step you are on and why) so the user can follow progress without opening collapsed tool logs.
  - For multi-step tasks (≥3 steps), use the `planning-with-files` skill (`.planning/task_plan.md`) and stop to switch approaches or ask the user after 3 failed attempts on the same error—never loop the same command.
- **Token-Efficient CLI (`rtk`)**: Prefix verbose terminal commands (`git`, `mvn`, `npm`, test runners, `cat`/`grep`) with `rtk` (e.g. `rtk git status`, `rtk mvn -B test`, `rtk npm run build`) to compress output and save context tokens.
