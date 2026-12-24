# Starfall

Online, browser-based, turn-based space colonization and conquest game for 2–4 players (AI players fill empty seats). It is inspired by a classic 1970s board game; all code, art and rules text here are original.

Working codename: Starfall. The name lives in [project.json](project.json) so it can be changed in one place.

## Status

Live on AWS at <https://starfall.kng-consulting.com> since 2026-12-23. It also runs on a local server ([Docs/local-server.md](Docs/local-server.md)). See [ProjectManagement/roadmap.md](ProjectManagement/roadmap.md).

## Layout

| Path | Purpose |
|---|---|
| `Client/` | Svelte + TypeScript + Vite browser client (PWA) |
| `Server/engine/` | Pure-Python game rules (no AWS imports) |
| `Server/lambdas/` | AWS Lambda handlers (thin wrappers over the engine) |
| `Server/local/` | Local HTTP server, storage and dev login for development |
| `Server/data/` | Game data and map definitions (JSON) |
| `Server/tests/` | pytest tests |
| `Infrastructure/` | Terraform (bootstrap, modules, dev/prod envs) |
| `Docs/` | Architecture, API spec, ADRs |
| `ProjectManagement/` | Roadmap, decisions, risks |
| `Prompts/` | Working notes: `ToDo.md`, `Done.md` |
| `Tools/` | Helper scripts |

## Local-only directories (gitignored)

`Original Game Specs/` and `Docs-private/` hold copyrighted source material and working notes derived from it. They are not part of the repository.

## Build and run

```
./run.sh setup    # create Server/.venv, install dependencies
./run.sh test     # setup + run all tests; fails below 90% coverage
./run.sh build    # setup + build
./run.sh run      # setup + start local server and client dev server
./run.sh all      # setup, build, test, run
./run.sh status   # what exists so far
```

In VS Code: Terminal > Run Build Task (Ctrl+Shift+B) builds, Terminal > Run Test Task runs the tests, and Terminal > Run Task lists "Starfall: Run" and the rest. "Starfall: Debug tests" is in Run and Debug.

### Test coverage

`./run.sh test` fails unless the tests cover more than 90% of the lines, branches and functions, of the server and of the client each.

- Server: `pytest-cov`, checked by `Server/tools/check_coverage.py`.
- Client: `npm run test:coverage` in `Client/` runs the unit tests and the click-through tests (Playwright, needs Chrome) and adds them up; the report is `Client/coverage/report/index.html`. Branches that Svelte itself adds around `{values}` and drop-down options are left out of the check (`Client/scripts/svelte-branches.js`); both figures are printed. The service worker is tested but not measured.

## Requirements

Python 3.14, Node 26. Terraform and the AWS CLI are needed only for deployment.

## License

Code: MIT. Real-star maps: CC BY-SA 4.0. Art and game text: all rights reserved. Details in [LICENSE](LICENSE).
