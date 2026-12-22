# Roadmap

Local first; move to AWS only when the owner declares the project "stable" (and Lambda supports Python 3.14).

- [x] 1. Directory tree, git, README, .gitignore
- [x] 2. Rules digest (private, `Docs-private/`) and engine data files (`Server/data/`), plus an errata list for the owner to rule on
- [ ] 3. Engine + tests (grid, map loading, pathfinding, route legality done; state, setup, movement, exploration, combat, colonization, production, scoring, views to do): map, star cards, movement, combat, production, tech, scoring
- [ ] 4. AI players (cautious / balanced / aggressive), rule-based
- [ ] 5. Local backend: Lambda handlers behind a local HTTP server (LAN-accessible), storage interface (in-memory/SQLite), dev login stub, local timer
- [ ] 6. Client: map viewer, orders, record sheet, lobby and game creation
- [ ] 7. Own artwork (counters, icons) and own rules text for in-game help
- [ ] 8. Local playtesting (owner + AIs + LAN players)
- [ ] 9. Stable gate -> Terraform, Cognito, DynamoDB adapter, CloudFront at starfall.kng-consulting.com (dev, then prod); switch to PRs
- [ ] 10. Friends beta; later: real-galaxy map, larger games, social sign-in, SES

Full decision list: [Prompts/ToDo.md](../Prompts/ToDo.md).
