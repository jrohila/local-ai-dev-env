---
name: code-server-web-preview
description: Configure and preview web backends and frontends inside the code-server Docker container using /proxy/<port>/ and /absproxy/<port>/ without host port mapping.
---

# Web Service Preview in `code-server`

You are running inside a `code-server` container where `code-server` itself listens on internal port **`18080`** (exposed on the host at `http://localhost:8080`). Users access your web services through `code-server`'s built-in reverse proxy from their host browser.

## Port Rules
- Standard app ports like **`8080`**, **`8081`**, **`3000`**, and **`5173`** are all free for your apps.
- **Never** bind or kill anything on `18080` (reserved for `code-server`).
- Bind servers to `0.0.0.0` or `127.0.0.1` inside the container.
- **Never** run a dev server (`npm start`, `npm run dev`, `vite`, `mvn spring-boot:run`) in `sync` mode—start it **once** in `async` mode or detached with `nohup ... > /tmp/server.log 2>&1 < /dev/null &` (never pipe through `tee` in the background).
- **Always** run checks (`lsof`, `tail`, `curl`, `npm run build`) in `sync` mode—never spawn `async` `sleep 60` loops and never poll `get_terminal_output` in a tight loop. Run `npm run build` (`sync`) to debug compile errors before starting a dev server.
- To wait for a started server before verifying (`curl`/Playwright), use **one** `sync` poll: `for i in $(seq 1 36); do ss -tln | grep -q :<port> && break; sleep 5; done`.
- Check `lsof -ti :<port>` before starting: if already running, keep it running for HMR unless a config change requires a restart. To free a port, use `lsof -ti :<port> | xargs -r kill` (never `sudo fuser`). Use `strictPort: true` in Vite so it never silently moves to another port.

## Proxy URLs & Path Handling

### 1. Backend APIs → `/proxy/<port>/`
`code-server` strips `/proxy/<port>` before forwarding, so backends work with zero code changes:
- Server listens on `127.0.0.1:8080` (e.g. Spring Boot default)
- Host browser URL: `http://localhost:8080/proxy/8080/`

### 2. Static / Vanilla HTML+JS Frontends → `/proxy/<port>/`
Use **relative paths** (`./style.css`, `./app.js`, `./api/...` or `../proxy/8080/...`) instead of root-absolute `/` paths (`/style.css`, `/api/...`).

### 3. SPA Frameworks (Vite / React / Next.js) → `/absproxy/<port>/`
`code-server` preserves `/absproxy/<port>` in the request path, so set the framework base path to match:

- **Vite (`vite.config.js` / `vite.config.ts`)**:
  ```js
  export default defineConfig({
    base: '/absproxy/5173/',
    server: { port: 5173, host: '127.0.0.1' },
  })
  ```
  Preview URL: `http://localhost:8080/absproxy/5173/`

- **Next.js (`next.config.js` / `next.config.mjs`)**:
  ```js
  export default {
    basePath: '/absproxy/3000',
  }
  ```
  Preview URL: `http://localhost:8080/absproxy/3000/`

- **Create React App (`react-scripts`)**:
  Add to `.env`:
  ```env
  PUBLIC_URL=/absproxy/3000
  WDS_SOCKET_PATH=/absproxy/3000/ws
  WDS_SOCKET_PORT=8080
  ```
  If using `react-router-dom`, set `<BrowserRouter basename="/absproxy/3000">` (once at root).
  Preview URL: `http://localhost:8080/absproxy/3000/`

## Always Print the Preview URL
Whenever you start a backend or frontend server, print the exact clickable URL (`http://localhost:8080/proxy/<port>/` or `http://localhost:8080/absproxy/<port>/`) for the user.
