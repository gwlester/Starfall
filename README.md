# Sun Barons

Online, browser-based, turn-based space colonization and conquest game for 2–4 players (AI players fill empty seats). It is inspired by a classic 1970s board game; all code, art and rules text here are original.

The name was Starfall until December 2026; the code, the storage and the AWS names still say `starfall`. What players see is the name in [project.json](project.json).

## Status

Live on AWS at <https://sunbarons.kng-consulting.com> since 2026-12-23. It also runs on a local server ([Docs/local-server.md](Docs/local-server.md)). See [ProjectManagement/roadmap.md](ProjectManagement/roadmap.md).

## Layout

| Path | Purpose |
|---|---|
| `Client/` | Svelte + TypeScript + Vite browser client (PWA) |
| `Plugin/` | The rules, maps and computer players: a plugin of the game engine ([Docs/game-engine.md](Docs/game-engine.md)) |
| `Server/app/`, `Server/board/` | Housekeeping: accounts, lobby, chat, time limits; and what it must know of maps and settings |
| `Server/aws/` | The Lambda handler |
| `Server/local/` | Local HTTP server, storage and dev login for development |
| `Server/data/` | Game data and map definitions (JSON) |
| `Server/tests/` | pytest tests |
| `Infrastructure/` | Terraform and `scripts/release.py`: test site first, then live ([Docs/aws-setup.md](Docs/aws-setup.md)) |
| `Docs/` | Architecture, API spec, ADRs |
| `ProjectManagement/` | Roadmap, decisions, risks |
| `Prompts/` | Working notes: `ToDo.md`, `Done.md` |
| `Tools/` | Helper scripts |

## Build and run

```
./run.sh setup    # create Server/.venv, install dependencies
./run.sh test     # setup + run all tests; fails below 90% coverage
./run.sh build    # setup + build
./run.sh run      # setup + start local server and client dev server
./run.sh all      # setup, build, test, run
./run.sh status   # what exists so far
```

In VS Code: Terminal > Run Build Task (Ctrl+Shift+B) builds, Terminal > Run Test Task runs the tests, and Terminal > Run Task lists "Sun Barons: Run" and the rest. "Sun Barons: Debug tests" is in Run and Debug.

### Test coverage

`./run.sh test` fails unless the tests cover more than 90% of the lines, branches and functions, of the server and of the client each.

- Server: `pytest-cov`, checked by `Server/tools/check_coverage.py`.
- Client: `npm run test:coverage` in `Client/` runs the unit tests and the click-through tests (Playwright, needs Chrome) and adds them up; the report is `Client/coverage/report/index.html`. Branches that Svelte itself adds around `{values}` and drop-down options are left out of the check (`Client/scripts/svelte-branches.js`); both figures are printed. The service worker is tested but not measured.

## Requirements

The game engine, a separate program that is not public, runs the games. Without it you can read and change everything here, and run the server's and the pages' unit tests that do not play, but not play.

Python 3.14, Node 26. Terraform and the AWS CLI are needed only for deployment.

## License

Code: MIT. Real-star maps: CC BY-SA 4.0. Art and game text: all rights reserved. Details in [LICENSE](LICENSE).
