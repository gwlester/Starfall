# Starfall

Online, browser-based, turn-based space colonization and conquest game for 2–4 players (AI players fill empty seats). It is inspired by a classic 1970s board game; all code, art and rules text here are original.

Working codename: Starfall. The name lives in [project.json](project.json) so it can be changed in one place.

## Status

Local development phase. Nothing is deployed to AWS yet. See [ProjectManagement/roadmap.md](ProjectManagement/roadmap.md).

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

## Requirements

Python 3.14, Node 26. Terraform and the AWS CLI are needed only for deployment.
