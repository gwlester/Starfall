# Done

## 2026-12-22

- Q&A rounds 1–3 completed in ToDo.md; decisions recorded.
- Directory tree, git repo, README, .gitignore created (branch `work/project-skeleton`).
- Step 2 rules digest: private digest, Server/data JSON (map, star cards, random generation, standard rules, expanded tech, scenarios, optional rules), map extraction tool; errata in ToDo Round 6.
- Round 6 errata folded; data files updated (star name spellings, factory/ISW/emigration/command-range notes).
- Round 10 folded; turn-resolution design approved (alliances open).
- Round 11 folded; alliances designed; design complete.
- Engine piece 1: hex grid, map loading, pathfinding and route legality (`Server/engine/`), 29 pytest tests passing. Local test env: `cd Server && python3 -m venv --without-pip .venv && pip --python .venv/bin/python install pytest` (no `python3-venv` package on this box), run `.venv/bin/python -m pytest`.
- Engine piece 2: rules data access, deterministic RNG (seed+counter, logged), game state (JSON round-trip), game setup (standard and Space Gamer #2 scenarios, shuffled decks, random AI level, advantages), opening purchase. 46 tests passing.
- `run.sh` (setup/test/build/run/all/status) and VS Code tasks, settings and launch configs.
- Engine piece 3: orders (split, merge, dissolve, move), validation (routes, destinations, command range, redirects), simultaneous movement with clouds, enemy stops, simultaneous arrivals, persisted routes. 70 tests passing. Space Gamer #2 start now places fleets at the home star.
- Engine piece 4: exploration (risk, cards or random tables, contacts, sightings). `turn.py` (movement then exploration), `view.py` (basic fog of war and private reports). 88 tests.
- Minimal dev viewer: `Server/local/server.py` (stdlib HTTP, dev login stub player1-3, LAN reachable) and `Client/viewer/index.html` (canvas map, no hex outlines, dotted routes with solid/hollow dots, command-range boundary, pan/zoom/pinch). `./run.sh run` starts it on port 8080.
- Engine piece 5: ship combat (`engine/combat.py`): attack table, simultaneous barrage rounds, targeting modes, Improved Ship Weaponry re-fire, withdrawal by standing order, server-picked retreat hex and destination, stalemate rule, 3-sided battles, no-warship case, standing orders (player level). Turn runner runs combat after exploration. 109 tests.
- Rule G advantages named (beavers, bwbach, alp, badgers); badgers limited to first round.
- Sides data (`Server/data/sides.json`: Beavers brown, Bwbach silver, Alp green, Badgers red) shown in the viewer. Engine piece 6: debarking (known planet or conditional "want"), colony attacks (bases, shields, conquest, stop-after-N, factory option), end-of-turn upkeep (capacity, conquest reversion/transfer, abandonment). 129 tests.
- Viewer: clouds drawn as one continuous soft layer per cloud group (prebuilt blurred layer, cached), no longer a set of separate blobs.
- Viewer and engine: fleet names (default names, rename, unique per player; shown in all reports), places shown as star names or (X, Y) from the map centre instead of grid labels, "Fleet 'name' at (X, Y) in transit to 'star'", "Fleet 'name' arrived at 'star'", Colonize panel (planet or best-planet-found, count). `turn.validate_orders` checks debark and standing orders at submission. 134 tests.
- Viewer: End turn warns (confirm dialog) when orders are unsent or when no orders were sent this turn.
- Viewer: real-valued (X, Y) coordinates (1.0 = one hex), straight dotted routes (bends only where the route goes around stars or clouds), "Manage fleets" popup (drag or tap ships between fleets at one place, new fleets, naming). Server `/api/reorganize` applies it immediately before turn 1 (all-or-nothing); later turns it becomes split/merge orders. 135 tests.
- Engine and viewer converted to real distance (no hexes): `space.py` (geometry, cloud routing), `travel.py` (one turn of travel), `gamemap` converts the original map's hex labels to coordinates once; fleets have `pos` and `at`; movement, combat retreat, exploration, view and the viewer all use real distances; waypoints supported in routes. 138 tests.
- Viewer: auto-skip turns when a player can do nothing (engine `turn.can_act`), orange command-range boundary, stars pulse independently, click a star for its card, history grouped by turn (collapsible). 139 tests.
- Production and research: engine (`production.py`: growth, IP, emigration with bonus, ships, installations, research with prerequisites, defaults for a missed submission), dev server endpoint and viewer production dialog; production phase follows turns 4, 8 ... 40. 159 tests.
- Viewer: Colonies panel; research grouped by track with each tech collapsible (owned, in progress, available, locked shown under their track); all panels always shown ('None' when empty). 162 tests.
- Fleet reorganization now applies immediately on any turn (fixes stacked reorganizations conflicting in one order set).
- Production screen offers every ship and installation, enabling those whose tech the current plan's research completes (spend in the same phase); live factory cost and limit. 164 tests.
- Production is now per colony: each colony produces every 4 turns from its settling turn; research progress is per colony and an owned tech works at all colonies at once; Colonies panel, star card and map ring show when production is due. 168 tests.
- Ravage order (rule 4.4.10): kill people of a colony you hold as conqueror, 1/3/5 million per corvette/cruiser/dreadnought at the star per turn; star-card control in the viewer; reports for both sides. 174 tests.
- AI players: rule-based, four levels (cowardly, cautious, balanced, aggressive, or random), same fog of war as humans; dev server seats via STARFALL_SEATS (default adds one balanced AI). Fix: a landing order may name a fleet split off in the same orders. 184 tests.
- Accounts, lobby, game creation and admin screen: SQLite storage (`Server/app/storage.py`), sign-up/sign-in with session cookies, first user `$USER` with every role signing in through PAM, admin can mark any user for PAM sign-in, roles join/view/creator/admin, create/join/leave/start/delete games with seats (open, invite, AI), side choice, visibility, deadline (missed turn kicks with the game policy), opening purchase option; turns resolve when every human has ended theirs; admin page with roles, disable, reset password, feedback list. Viewer moved to game.html?g=<id>; lobby.html and admin.html added. Optional HTTPS (self-signed). `./run.sh dev` for test users and a demo game. 195 tests.
- Sessions use an Authorization: Bearer header instead of a cookie (token in local storage, or in the URL fragment between pages when storage is blocked).
- Sessions end after 15 idle minutes (each action extends; background checks do not) and 12 hours after sign-in; expired sessions are cleaned up; the sign-in page says why. 197 tests.
