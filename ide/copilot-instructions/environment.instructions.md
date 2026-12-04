---
applyTo: "**"
---

# Container Environment Rules (`code-server`)

You are running inside a `code-server` Docker container (`code-server` itself listens on internal port `18080`, mapped to `http://localhost:8080` on the host).

- **Ports**: `8080`, `8081`, `3000`, and `5173` are free for your apps. Never bind or kill port `18080`.
- **Backend APIs / Static Apps** → `http://localhost:8080/proxy/<port>/` (`code-server` strips `/proxy/<port>`).
- **Frontend → Backend API Calls**: In React/SPA code (`fetch` / `axios`), **never** call `http://localhost:8080/<path>` (that hits `code-server` and returns `Not found.`). Always use `/proxy/<backend-port>/<path>` (e.g. `fetch('/proxy/8080/id')` or `baseURL: '/proxy/8080'`).
- **SPAs (Vite / React / Next.js)** → `http://localhost:8080/absproxy/<port>/` (`code-server` preserves `/absproxy/<port>`):
  - **Vite**: set `base: '/absproxy/5173/'` in `vite.config.*`.
  - **Next.js**: set `basePath: '/absproxy/3000'` in `next.config.*`.
  - **Create React App (`react-scripts`)**: set `PUBLIC_URL=/absproxy/3000`, `WDS_SOCKET_PATH=/absproxy/3000/ws`, and `WDS_SOCKET_PORT=8080` (e.g. in `.env` or the `start` script), and `basename="/absproxy/3000"` on `<BrowserRouter>` if using `react-router-dom`.
- **Java / Maven**: Eclipse Temurin JDK 25 and Maven 3.9.9 are pre-installed; use `<maven.compiler.release>25</maven.compiler.release>` and non-interactive `mvn -B`.
- **Preview URLs for the User**: Always print **`http://localhost:8080/...`** (host port `8080`), never internal port `18080`—and for React/SPAs always print **`http://localhost:8080/absproxy/<port>/`** (not `/proxy/<port>/`).
- **Token-Efficient CLI (`rtk`)**: Prefix verbose terminal commands (`git`, `mvn`, `npm`, test runners, `cat`/`grep`) with `rtk` (e.g. `rtk git status`, `rtk mvn -B test`, `rtk npm run build`) to compress output and save context tokens.
