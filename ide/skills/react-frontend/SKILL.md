---
name: react-frontend
description: Build and connect React frontends (Vite or Create React App) inside the code-server container, including /absproxy/ base paths, HMR WebSockets, and /proxy/<backend-port>/ API calls.
---

# React Frontend in `code-server`

## 1. Calling Backend APIs from React
Never hardcode `http://localhost:8080/...` in `fetch()` or `axios`—port `8080` on the host is `code-server`, so `http://localhost:8080/id` returns `Not found.` from `code-server`.

Always call backend APIs through `code-server`'s `/proxy/<backend-port>/` path (same-origin, zero CORS):
- **Backend on port `8080`**: use `/proxy/8080/...` (e.g. `fetch('/proxy/8080/id')` or `axios.create({ baseURL: '/proxy/8080' })`).
- **Backend on port `8081`**: use `/proxy/8081/...`.

`code-server` strips `/proxy/<port>` before forwarding, so a request to `/proxy/8080/id` reaches your backend as `/id`.

## 2. Serving React under `/absproxy/5173/` (or `/absproxy/3000/`)
- **Vite (`vite.config.js` / `vite.config.ts`)** (**strongly preferred**—starts in seconds; avoid `create-react-app` / `react-scripts` for new apps, as Webpack scans `node_modules` slowly over host bind mounts):
  ```js
  export default defineConfig({
    base: '/absproxy/5173/',
    server: { port: 5173, host: '127.0.0.1', strictPort: true },
  })
  ```
  Preview URL: `http://localhost:8080/absproxy/5173/`
- **Create React App (`react-scripts`)** (existing projects only):
  In `.env`:
  ```env
  PUBLIC_URL=/absproxy/3000
  WDS_SOCKET_PATH=/absproxy/3000/ws
  WDS_SOCKET_PORT=8080
  ```
  Preview URL: `http://localhost:8080/absproxy/3000/`

### Tailwind CSS Compatibility
- **Vite**: use `@tailwindcss/vite` (Tailwind v4).
- **Existing `react-scripts@5` projects**: `react-scripts` hardcodes Tailwind v3 in its internal Webpack config and ignores `postcss.config.js`. Always pin `tailwindcss@^3` and use `@tailwind base; @tailwind components; @tailwind utilities;` in `src/index.css`—do **not** install Tailwind v4 (`@tailwindcss/postcss` will fail).

## 3. Routing (`react-router-dom`)
- Mount `<BrowserRouter basename="/absproxy/3000">` (or `/absproxy/5173`) **once** at the app root (`index.js` or `App.js`, never both).
- Always use `<Link to="/dashboard">` from `react-router-dom` instead of `<a href="/dashboard">` so navigation stays inside `/absproxy/<port>/` without full-page reloads.

## 4. Preview URLs
- Always print **`http://localhost:8080/absproxy/<port>/`** for the user (host port `8080`), never internal port `18080`.
