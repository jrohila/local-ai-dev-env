# Local AI Dev Env

A Docker Compose setup for running AI coding agents locally on a single 12 GB GPU.

![VS Code Web at localhost:8080 with Copilot Chat and both local models in the dropdown](docs/images/copilot%20with%20local%20models.png)

## Why this exists

In local agentic coding, the main problem is often not just having a big GPU or a good model. The real problem is having a usable working environment and an agentic workflow that actually works day to day.

To solve that, this project uses VS Code and GitHub Copilot Chat as the agent harness. If you already know how to use VS Code and Copilot, you can test right away whether local models are good enough for your own projects. Once you can see how the workflow feels on modest hardware (like a single 12 GB RTX 5070), the decision becomes straightforward on price and quality: is it better for you to keep paying per token for remote models, or to run locally and invest in faster hardware?

Running models locally also forces a constant tradeoff between speed and capability. You can speed things up by using a smaller model or dropping to a lower quantization, but if you push precision too low, the model starts breaking tool calls and stops being useful. Instead of picking one compromise for every task, this setup gives you two models: a fast 9B model for quick interactive coding, and a 35B Mixture-of-Experts (MoE) model that only activates a subset of its weights per token. The 35B model is slower, but it keeps tool calling and reasoning solid when the smaller model is not enough.

## How it works

A 12 GB GPU has a hard limit: it cannot hold a fast everyday model and a larger, smarter model in video memory at the same time. If you try to run both, you run out of VRAM. If you stop and start containers by hand every time you want a different model, you break your flow.

This stack solves that with three pieces that work together:

1. **The browser IDE (`http://localhost:8080`)**
   You get VS Code in your browser with Copilot Chat and Cline already wired up, along with Java 25, Maven, Node.js 22, and Python. When you first start the stack, a small waiting page shows you when the AI backend is still downloading or loading, then opens VS Code automatically once it is ready.

2. **The traffic-cop proxy (`ai-proxy`)**
   Your editor sends all AI requests to one local endpoint. The proxy looks at which model you picked in the dropdown. If that model is already running, it passes the request through. If the other model is running, the proxy stops the idle model container, starts the one you asked for, waits for it to load, and then sends your request.

3. **Two model tiers**
   - **Fast daytime model (`Qwen3.5-9B` via LM Studio):** Fits completely inside 12 GB of VRAM, so replies feel snappy for everyday coding, quick edits, and back-and-forth debugging.
   - **Heavy overnight model (`Qwen3.6-35B-A3B` via Strata):** Too large for 12 GB of VRAM on its own, so Strata splits it between your GPU and system RAM. It is slower, which makes it better for harder planning or leaving an agent to work through a bigger task.

### Built for web development

While you can build any kind of software in this container, the environment is web-centric and geared toward basic web development. You use VS Code through your browser, and any web app or API you run inside the container is previewed through your browser too using `/proxy/{PORT}` or `/absproxy/{PORT}`.

Because serving apps through a reverse proxy inside a container has a few quirks, the environment includes a custom [web preview skill](ide/skills/code-server-web-preview/SKILL.md) that teaches the AI how the container is wired up and how to configure routes and base paths automatically. That way, the agent can build and serve working web apps without you having to fix proxy URLs by hand.

## Why it runs in a container

- **Safety boundary and autonomy:** Coding agents can run terminal commands freely inside the IDE container, so keeping them in a container means they can only see the container and its network connection. They cannot delete your host hard drive or touch your personal files. Because of that safety net, auto-approval is turned on and the max request limit is raised to 200, so the AI can keep running commands, testing, and iterating on tough problems on its own for as long as it needs.
- **Shared host workspace:** Every project you build lives in the `./workspace` folder on your host machine. If a local model ever hits a wall and cannot finish a task, you can open that same `./workspace` folder directly on your host with Claude, Antigravity, or VS Code using a remote cloud model to get unstuck.
- **You control git:** Because the project files sit on your host, you stay in charge of git commits, branches, and pushes, rather than letting the local model manage your repository history.

## Quick Start

**What you need:** Docker with GPU support, an NVIDIA GPU with at least 12 GB of VRAM, and around 64 GB of system RAM if you plan to use the larger 35B model.

1. **Start the stack:**
   ```bash
   docker compose up -d --build
   ```
   A default `.env` file is already included and tuned for a 12 GB GPU. On startup, only the fast 9B model loads so there is no memory conflict. Model weights are stored in Docker volumes, so restarts and rebuilds will not re-download them.

2. **Open the editor:**
   Go to [http://localhost:8080](http://localhost:8080). If the 9B model is still downloading or loading, the page will show its progress and switch into VS Code as soon as it is ready.

3. **Pick a model and start coding:**
   In Copilot Chat or Cline, choose either `qwen3.5-9b (LM Studio)` for fast interactive work or `qwen3.6-35b-a3b (Strata)` for heavier tasks. Switching models in the dropdown handles swapping the containers for you.

   *(Note: Inline ghost-text completions in VS Code still require a GitHub Copilot subscription, and you should avoid running Copilot Chat and Cline requests at the exact same time.)*

## Further reading

For previewing web apps built inside the container, `.env` tuning options, useful Docker commands, and the full design log, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
