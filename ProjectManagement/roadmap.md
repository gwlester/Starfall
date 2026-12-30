# Roadmap

Developed locally first; live on AWS at <https://sunbarons.kng-consulting.com> since 2026-12-23.

- [x] 1. Directory tree, git, README, .gitignore
- [x] 2. Rules digest (private, `Docs-private/`) and engine data files (`Server/data/`), plus an errata list for the owner to rule on
- [x] 3. Engine + tests: map, star cards, movement, combat, production, tech, scoring
- [x] 4. AI players (cautious / balanced / aggressive), rule-based
- [x] 5. Local backend: Lambda handlers behind a local HTTP server (LAN-accessible), storage interface (in-memory/SQLite), dev login stub, local timer
- [x] 6. Client: map viewer, orders, record sheet, lobby and game creation
- [x] 7. Own artwork (counters, icons) and own rules text for in-game help
- [x] 8. Local playtesting (owner + AIs + LAN players)
- [x] 9. Stable gate -> Terraform, Cognito, DynamoDB adapter, CloudFront at starfall.kng-consulting.com (dev, then prod); switch to PRs
- [ ] 10. Friends beta; later: real-galaxy map, larger games, social sign-in, SES

Full decision list: [Prompts/ToDo.md](../Prompts/ToDo.md).
