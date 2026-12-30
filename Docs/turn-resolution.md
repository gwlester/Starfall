# Turn Resolution Design

> **Revision (2026-12-22): real distance.** Sections 2 to 5 were written for movement in steps from space to space, as on the original board. Where they say step or adjacent, the real-distance rules in section 12 hold. Distances are in units (section 12).


Status: **approved design** (Round 10, 2026-12-22). Alliances settled in Round 11.

This document describes how one game turn is submitted and resolved on the server. It is the contract for the rules, which are in `Plugin/starfall/` ([game-engine.md](game-engine.md)); numbers are in `Plugin/starfall/pack/`.

## 1. Turn lifecycle

1. **Open.** The server publishes each player's view (section 10) and opens order submission. The deadline clock starts.
2. **Submit.** Each human submits an order set. They may resubmit freely until resolution; the last one wins. AI players produce their orders at resolution time, from their own view only.
3. **Resolve.** Resolution starts when every human still in the game has submitted, or when the deadline passes. A human with no submission at the deadline is kicked, and their position is handled by the creator's setting (AI takeover, removal or freeze). A frozen position gets "no new orders" and keeps its standing orders.
4. **Phases**, in order: movement, exploration, ship combat, colony attacks, ravaging (6a), debarking, end of turn, production of due colonies (sections 3–9).
5. **Production.** After every 4th turn there is a production phase (section 9), with its own submission. It uses the game's normal turn deadline. Missing a production submission never gets a player kicked.
6. **Game end.** After the final turn, or when one or no humans remain. Scoring per `scoring` in the rules data.

Resolution is deterministic given the stored game state, the orders and the game's random seed. The seed is generated from a secure source at game creation and never sent to clients. Every roll is logged with its purpose, so finished games can be replayed exactly.

## 2. Orders

An order set holds only *intents*. The server validates every order against the player's own state and knowledge. An invalid order is rejected at submission with a reason; it is never silently dropped at resolution.

| Order | Content |
|---|---|
| Move | ship group or task force → destination star (or any point, once the player has Unlimited Ship Communication), plus an optional route (list of points) |
| Task force | form, merge, split or dissolve; at most 15 task forces |
| Explore | per star: explore (default) or skip, to protect scouts and transports |
| Standing orders | per task force or star: targeting, withdrawal, colony attack; defaults in section 5.4 |
| Debark | transports at a star → a known planet, with a count. Or the conditional form: "land up to N on the best planet of type terran / sub-terran / any, if there is one", applied after exploration |
| Conqueror actions | `ravage`: kill population of a held colony (section 6a). Destroying a held colony's factories is not built yet |
| Command posts | place or move, only when the visible command posts option is on |

**Destinations persist.** A ship keeps moving toward its destination on later turns without new orders until it arrives.

### 2.1 Route legality (the communication rule)

Without Unlimited Ship Communication:

- A destination may be set only while the ship is at a star (or entering the map). It may not be the star the ship last left.
- A ship in transit may change destination only when its route passes through a star, and the change takes effect from that star.
- **Routes must be shortest, with allowed detours.** Let *A* be the set of stars (other than the destination) and clouds that the route avoids. The route is legal if its length equals the shortest distance in the map with *A* removed. This allows detours around stars and clouds, and nothing else. If no route is given, the server picks one of the shortest routes, avoiding clouds if that costs no extra distance.

With Unlimited Ship Communication, any route and any destination point may be set each turn.

### 2.2 Command range

For non-scouts without Unlimited Ship Range, every point where a ship *ends* this turn must be within 8 units (12 with Extended Ship Range, 16 with Advanced Ship Range in the expanded variant) of a range source.

- **Range sources:** any own colony (hidden mode, the default), or own command posts (visible mode, a game option). In both modes the own entry point also counts.
- Range sources are measured at the start of the turn.
- A move that ends out of range is rejected at submission.
- **Range lost mid-game:** if a ship is out of range at the start of a turn because a colony was lost, its only legal order is to move back into range by the shortest route.

## 3. Movement

Movement is simultaneous and continuous in time. Each ship with speed *s* takes its *k*-th step at time *k/s* (k = 1…s), so the turn runs from time 0 to 1.

- **Same time.** Events at the same time happen together.
- **Clouds.**
  - A ship may enter a cloud only if it began the turn adjacent to it. Entering a cloud ends its move.
  - A ship that begins the turn inside a cloud moves 1 unit: one step at time 1.
  - A ship leaving a cloud at the start of its turn moves at full speed.
- **First turn.** The entry point counts as the first step.
- **Stopping at enemies.** When a ship comes to a star at time *t* and an enemy ship is there at time *t*, the ship stops and loses the rest of its move. "There at time *t*" covers both stopped enemy ships and ones entering at the same moment. Ships of different players that meet away from a star ignore each other.
- **Arrival.** A ship that reaches its destination stops there.
- **Who "arrived this turn".** This is recorded per ship and star. It is used for withdrawal order in combat (section 5).

## 4. Exploration

For each player and each star where that player has a ship that has stopped (not just passed through), unless the player chose to skip that star:

1. **Risk.** Applies if the player has not explored this star before. Roll a d6 for each scout and transport, unless a warship of the same player is present. A roll of 1 destroys the ship; a destroyed transport's passengers die.
2. **Planets.** If at least one ship of the player is still there, the player learns the planets. The system is generated (`Server/data/random_star_systems.json`) the first time anyone explores it; there are no card decks.
3. **Contacts.** The player learns which enemy ships are at the star and which enemy colonies are there. Size, factories and bases stay hidden; a planet shield is revealed.

**Passing ships.** A colony owner is told about every enemy ship that entered or passed through a star holding one of their colonies this turn.

## 5. Ship combat

A battle happens at every star that holds warships of one player and ships of at least one other player, or ships of two or more players where at least one side has warships. Battles at different stars are independent.

### 5.1 No warships on any side

If ships of several players share a star and none of them has warships, there is no battle. Ships that arrived this turn are moved out (section 5.5). If all arrived this turn, the side with fewer ships moves out; on a tie, all of them do.

### 5.2 A round

Combat by points, a battle type of the game engine; the numbers are in `pack/blocks.json`, "battle_points". Games begun before this way of fighting go on with the older table of hits.

| | Offense | Defense | Hull | Hit on |
|---|---|---|---|---|
| Corvette, patrol boat | 3 | 1 | | 1-2 |
| Cruiser, gunboat | 10 | 3 | | 1-3 |
| Dreadnought, monitor | 22 | 10 | | 1-4 |
| Missile base, advanced, mega | 3, 10, 22 | 1, 3, 10 | | 1-4 |
| Carrier I, II, III, IV | 0 | 3, 10, 15, 20 | 10, 22, 33, 44 | 1-3, 1-4, 1-4, 1-4 |
| Scout, survey ship | 0 | 0 | 1 | 1 |
| Transport, trader, habitat ship | 0 | 0 | 1 | 1-3 |

1. **Shots.** Each point of offense a ship has left is one shot. Its standing orders (5.4) say at whom. Ships of one side know what the others of it fire at. Unarmed ships are fired at only when no warship or carrier can be. Warships and boats screen the carriers of their side: a carrier is a target only for shots left over when each ship of the screen has been given enough to destroy it, or when there is no screen.
2. **Fire.** All sides fire at once, one six-sided die for each shot. Badgers fire before the others.
3. **Defense.** Each point a ship has left stops one hit a round, as its standing orders say.
4. **Damage.** Each other hit takes one point, of offense, defense or hull by chance, in proportion to what is left. At none the ship is destroyed. For each point of damage there is also 1 chance in 100 that the ship is destroyed at once (a lucky hit).

**Improved Ship Weaponry** raises offense to 4, 13 and 28, **Improved Defense** raises defense to 2, 4 and 13 (carriers III and IV: 19 and 25). A damaged ship has the same part of the higher number. They do not change what a ship can take.

**Damage stays.** Its owner sees it, others do not. At the end of a turn (block `mend`) a ship at a star with a free colony of its owner is whole again. Elsewhere, a ship damaged this turn gets back up to a quarter of its points, rounded up; more only at a colony. In a split the most damaged go to the new fleet.

### 5.3 After each round

- **Withdrawal.** Each side checks its withdrawal order.
  - Sides decide in this order: those that arrived this turn first. If several sides arrived, fewer warships goes first; a remaining tie is decided by a logged roll.
  - A side that withdraws leaves at once and is out of the battle. Later sides see the new situation before deciding.
- **End of battle.** The battle ends when ships of only one player remain, or when no side has warships left. In the second case, the sides that arrived this turn withdraw.
- **Stalemate cap.** If 3 rounds in a row do no damage, the side that arrived this turn withdraws. If both arrived, the side with fewer warships withdraws.

### 5.4 Standing orders (defaults)

- **Targeting:** the strongest first, warships before others. Options: the weakest first, or spread (each ship begins with another one).
- **Offense:** enough to destroy one, then the next. Options: everything at one, or divided evenly over all.
- **Defense:** stops hits as they come. Options: divided evenly among those who fire at the ship (what one of them does not use is wasted), or all against the one with the most shots.
- **Withdraw:** when enemy combat strength is at least 3× ours after a round. Never when defending a star that holds our own colony. Options: never, after N rounds, or at an X:1 ratio.
- **Combat strength:** what part of all the points of the other side a round would destroy on average, after its defense.
- **Unarmed ships:** scouts and transports withdraw with their side. If their side has no warships left, they withdraw at the first chance.
- **Per-fleet overrides:** a `standing` order with `fleet_id` sets targeting, withdraw or colony attack for that fleet only (the value `default` goes back to the empire's order). Applied at the start of the turn, or after movement for a fleet a split or merge makes this turn. A split keeps the parent's overrides; a merge keeps them only if all the merged fleets agree. In battle, if any fleet of a side has its own withdraw order, each fleet decides for itself (side strengths still decide the ratio); fleets with immobile ships stay. Each warship aims by its own fleet's targeting. In a colony attack only fleets set to attack fire, and each stops after its own round limit.
- **Screen:** a "Standing orders" panel for the whole empire (including destroying your own factories when half an attacked colony's bases are lost) and a box under the selected fleet for its overrides. Both are sent with the turn's orders.

### 5.5 Where they retreat to

Withdrawing ships of one side go together to one point 1 unit away, chosen by the server. In keeping with the original, where the opponent chooses, the server picks the point that is farthest from the retreating player's nearest colony. Ties are broken by a logged roll.

Retreated ships get the default destination: the nearest star holding an own colony, other than the star just left. Failing that, the nearest star other than the one just left.

### 5.6 More than two players in one star

All sides fight in the same rounds. Each warship picks targets among all enemies. Allies (section 11) are not enemies.

## 6. Colony attacks

Colony attacks happen after all ship battles, at stars where the attacker is the only player with ships left.

1. **Whether to attack.** The colony-attack standing order decides it. The default is to attack every enemy colony where we have warships.
2. **Shielded colonies** can't be attacked. **Undefended colonies** (no bases, no shield) are conquered at once.
3. **Rounds.** Otherwise barrage rounds are fought between our warships and the colony's missile bases. The first round is mandatory, and there is no retreat. After each round the attacker may stop, by the "stop after N rounds" order; the default is to continue.
4. **Defender's factories.** After each round, the defender's standing order may destroy their own factories. The default is never.
5. **Conquest.** The colony is conquered when all bases are destroyed and at least one attacking warship is at the star.
6. **Several colonies** at one star are attacked one after another, largest population first.

## 6a. Ravaging (rule 4.4.10)

A player holding a colony as conqueror may order its people killed: `ravage` (star, planet, count).

- It runs after colony attacks, so a colony conquered this turn can be ravaged in the same turn.
- Limit per turn, from the player's warships at that star: 1 million per corvette, 3 per cruiser, 5 per dreadnought. Several orders at one star share the limit, in the order given. A larger count is cut to the limit.
- At submission the colony must be a known enemy colony that no third player holds. When the order runs, the player must hold it as conqueror; otherwise nothing happens and the player is told why.
- A colony ravaged to 0 is abandoned (its factories go with it).
- Both the ravager and the owner see the result in their reports.

**Destroying factories:** `destroy_factories` (star, planet, count) destroys up to all the factories of a colony the player holds as conqueror. No warship limit. It runs at the end of the turn, before conquest upkeep, so a colony conquered this turn qualifies. Both players see the result. The AI does it, along with ravaging, when enemy warships come to take a colony back.

## 7. Debarking

Debark orders are applied after combat and colony attacks.

- A transport must be at the planet's star.
- A fleet may land on several planets of its star in one turn, with one order for each; they are carried out in the order given. With groups of 5 (rule A), the last landing may be all that is left.
- The planet must be empty or hold an own colony.
- Barren planets need Controlled Environment, and only transports built after that tech was acquired may settle them.
- An order that is no longer possible, because the transport died or the planet was taken, is skipped and reported.

**Conditional debark orders** are resolved after exploration. They pick the best matching planet: terran before sub-terran before minimal-terran before barren, then largest capacity, then mineral-rich. They land up to N colonists without going over capacity.

## 8. End of turn

- **Capacity.** Population over a planet's capacity dies.
- **Sieges and conquest.** Status is updated. A conquered colony with no conqueror warship left at its star reverts to its owner. A third player who now holds the star becomes the conqueror, and the "no EDP in the next production" rule applies.
- **Abandoned colonies** (no population) are removed and their factories destroyed.
- **Draconis guards** (rule H2): no state change here; they are replenished at production.
- The turn counter advances. If the turn number is a multiple of 4 (and not the final turn), the production phase follows.

## 9. Production (per colony)

There is no global production phase. Each colony has its own cycle of four turns, counted from the turn its colonists landed.

- A colony settled on turn 3 produces at the end of turns 7, 11, 15 ... Home colonies of the quick start count as settled on turn 0 (first production at the end of turn 4).
- No colony produces at the end of the last turn. A colony keeps its cycle after conquest.
- Production happens at the end of the turn, after combat, colony attacks and landing. The player's production entries are sent together with that turn's orders.

1. **Server publishes**, for each colony due this turn: growth, EDP, emigration bonus limit, capacity, what can be bought and research progress.
2. **Player submits** one entry per due colony: emigrants (transports are auto-loaded), ships, installations, research EDP.
3. **Validation (per colony).**
   - A colony can't spend more than its own EDP.
   - Items need their tech, but a tech completed earlier in the same turn counts: first by the same colony's research, then for colonies after it (ordered by star name, planet).
   - An invalid entry falls back to the default for that colony only.
4. **Applied per colony in order:** growth, EDP, research, emigration and bonus, purchases.
   - Unspent EDP is lost. Population over capacity that hasn't emigrated is lost.
   - Conquered colonies yield no EDP in the first production after conquest (when it is at least four turns after the conquest), and do not grow.
5. **Colonies share research** (option `shared_research`, on for new games unless the creator switches it off): what any colony pays for a tech adds up in one fund of the player, in the order above; when it is paid in full, every colony has it at once. More than is still needed is refused.
   **Without that option research belongs to the colony that paid it.** Progress at different colonies is not added together. The first colony to pay a tech in full gives it to the player and to every colony at once (R23-4). The other colonies lose their progress on it, and EDP they pay into it the same turn is lost.
6. **New ships** appear at the colony's star.

The default for a missed entry: that colony's EDP goes to the research it funded most recently, or is lost if there is none.

## 10. What each player sees

A player's view holds only:

- **Own state:** all of it.
- **The map and star colors.** With the random generator's hidden-colors option, unexplored stars show no color.
- **Planets** of stars the player has explored.
- **Enemy ships** seen this turn: at stars where the player has ships, and passing through stars with the player's colonies. Ships are shown by type and count. Task forces are opened up only in battle.
- **Enemy colonies** found by exploration: owner and shield only, unless conquered or attacked.
- **This turn's report:** own movement results, exploration rolls, battles the player took part in round by round, colony attacks, debarking, and production results.
- **Other players** (`engine/identity.py`):
  - A seat is one of the four races or a Human. The game's creator chooses how races are given out: each player picks (race or Human), by entry point, or at random. With rule G, a race's advantage goes with the race; Humans have none.
  - A Human picks their own name and color: not a race's name or color, not gray, not "Unknown ...", and clearly different (RGB distance 60 or more) from the other players' colors. Defaults: "Humans 1", "Humans 2" ..., flesh pink first.
  - Players not met yet are gray and called "Unknown 1", "Unknown 2" ...; their race, AI status and entry point are hidden.
  - Two players meet when their fleets or colonies share a star at the end of a turn, when they fight (battle, colony attack, conquest, ravage), or when one sights the other's ships. Both get a "contact" report entry.
  - Once met, a player shows their real name and color. Each player may give any met player a private name and color, which nobody else sees.
  - In the lobby, a seat's race, Human name and entry point are shown only to its own player; the pickers show which races and entry points are taken, not by whom.

Nothing else leaves the server. AI players get the same view.

## 10a. Players who leave (`engine/seats.py`)

- A human who misses a deadline is kicked; a human may also resign (game page, Resign). Both follow the game's policy: an AI of the creator's chosen level takes over the empire, the empire is frozen (stays, does nothing), or it is removed (fleets and colonies disappear).
- Players who have met the leaver get a report line; the others hear nothing.
- The creator may let a player back in from the game's details page while rejoins are left (game setting, default 0); not after "removed". The AI hands the empire back at once.
- A game that started with two or more humans ends when one or none is left (the last human standing wins); a solo game ends when its human leaves. Players who left, or whose empire an AI plays, do not count as humans.
- **Elimination:** at the end of a turn, a player still in the game with no fleets and no colonies is eliminated (`player_eliminated`). An eliminated human no longer counts as a human for the rule above.
- **Last turn:** when the last turn is resolved the game ends with a `game_over` event (reason `turns`).
- These events, and the start of the game, also go to the game chat and to the players' announcements (`Server/app/talk.py`).

## 10d. Optional rules A-F

- **A, simple growth:** no emigration bonus; growth is population/5 on terran and /10 on sub-terran, rounded to nearest. **A option, groups of 5:** emigrants, transport splits and landings go in fives, except a whole colony or all of a fleet's transports.
- **B:** cruisers, gunboats and advanced missile bases hit corvettes and patrol boats on 1-3 (not 1-2).
- **C:** Robotic Industry allows at most 4 factories per million people.
- **D, weaker shields:** attacking ships need 1 less on the die, instead of being blocked; defending fire is unchanged; the shield falls when the last base does (at once if there are none).
- **E:** Unlimited Ship Range gives range 16.
- **F:** a colony may put at most 1 EDP per million people into research each production.
- **H2, Draconis guards** (`engine/neutral.py`): 5 neutral dreadnoughts at Draconis that never move, never withdraw and fight anyone who arrives. At the end of each turn they come back to 5, unless all were destroyed and some player has a warship there: then they are gone for good. Neutrals use the owner id `neutral` (not a player: no production, no contact, no score).
- **Ways to win added:** "guarded system" (turns the guards on): the player holding Draconis with a warship when the guards fall wins; "secret target" (needs rule D): each player is secretly given another player at the start and wins when that player is eliminated.
- **Expanded tech variant** (creation option): its own research tree. Corvettes need Corvette research (also for the opening purchase). Carriers can be researched (10o, rule U). Mega missile bases (30 EDP, class 3) defend colonies. Climate control (25 EDP, at most once at each production) makes a planet one class better at once. It goes with terraforming (rule K), but not on one planet at the same time. Scout Speed +1 adds 1 to fleets of only scouts. Advanced Ship Range gives range 16. Improved Defense: see 5.2.

## 10e. Random disasters (`engine/disasters.py`)

Creation option: off (default), rare (1 in 120 per colony per turn), normal (1 in 60) or often (1 in 30). Runs at the end of the turn, after the Draconis guards. Neutral colonies are not struck.

- **Kind** (when a colony is struck): meteor 45%, plague 30%, solar flare 15%, asteroid 10%.
- **Meteor:** 2 million and 1 factory. A shield stops it; each missile base (any kind) stops it on a 1-in-3 roll.
- **Asteroid:** half the people (rounded up), factories and bases (rounded down). Each advanced or mega missile base stops it on 1-in-3; a shield makes it a quarter instead.
- **Solar flare** (the whole star, once a turn): each unshielded colony loses a quarter of its people (rounded up); each ship there is lost on a 1-in-6 roll.
- Meteors, asteroids and flares never empty a colony (at least 1 million is left).
- **Plague:** level 1-5 (weights 5,4,3,2,1). Lasts max(1, 1 + level − Medicine) turns and kills (1 + level) million each of them, starting the turn it breaks out. Each Medicine level (Sanitation 20, Vaccines 45, Antivirals 80, Gene Therapy 130, Nanomedicine 200 EDP; a research track only in games with disasters or bioweapons, and cheaper with bioweapons) stops an outbreak or infection on a 1-in-5 roll per level; level 5 stops all.
- **Spread:** a fleet at a plague star at the end of a turn that is elsewhere at the end of a later turn carries the plague (splits and merges keep it). At its next star with colonies, each colony of the fleet's owner catches it 1 in 2, any other 1 in 10; then it carries no more.
- **Coming back:** a colony the plague empties is abandoned. A colony founded on that planet within 8 turns: the plague returns (same level) 1 to 4 turns later, 1 in 2 for the same player, 1 in 20 for another.
- **Who hears:** the owner, and players with ships at that star (History). The owner also gets an announcement.

## 10g. Bioweapons (`Plugin/starfall/blocks/plagues.py`)

Creation option, off by default. Only in the plugin: the old server never had it. A plague is made against one species (a race; Humans are everybody without one) and can be kept until it is used.

- **Research:** Medicine comes in, at 15, 30, 50, 75 and 100 EDP (also when random disasters are on). The track Bioweapons: Xenobiology 15 (needs Sanitation), Tailored Pathogens 45, Delayed Onset 25 (needs only Xenobiology), Resistant Strains 70 (needs Tailored Pathogens).
- **Projects:** with Xenobiology, one per species met, 10 EDP a try, any number of times. Paid in full, it works at the end of that turn with a chance of 10% + 10% per level of the three (Xenobiology, Tailored, Resistant) + 2% per turn since the meeting (at most 20%) + 10% for knowing a world of theirs, at most 80%. After three failures the fourth works. The player alone sees the chances.
- **The plague:** level = the number of the three technologies known, or one more (1 in 2). With Resistant Strains it is hard to cure: the victim's Medicine counts one level less.
- **Delayed onset** is chosen when the project is paid for: none, 2, 4, 6 or 8 turns. The real delay is rolled at the release, up to 25% shorter or longer (rounded outward), and nobody is told.
- **Release** (order `release`: star, planet, plague): after the turn's battles. It needs a fleet of the player's at the star, somebody of that species living there, and, if the owner forbids landing, a warship. If it fails, the plague is kept. The player is told whether it was released, not whether Medicine stopped it.
- **Outbreak:** each Medicine level stops it on a 1-in-5 roll per level. It lasts max(1, 1 + level − Medicine) turns and kills (1 + level) million in each, as a natural plague does. It is reported as an ordinary plague, and who made it is written down nowhere, not even in the saved game.
- **Spread:** a fleet that leaves a sick star carries it to the next star where that species lives; each colony there catches it 1 in 2. It does not strike other species.
- **Standing order `visitors`** (whole empire): `welcome` (default), `forbid` or `fire`. Unless welcome, fleets of only scouts have to leave the star, if their owner has no warship there. With `fire` each missile base first shoots once at them.
- **Star charts:** every group with scouts or colony ships (transports) keeps a log of the stars it stopped at and its owner explored. Splits copy it, merges join it, and a group left with only warships loses it. A colony keeps the log of the group that founded it; home colonies have none. After releases, at each star: a visitor with a log and no warship there, and every other owner of a colony there who lets visitors land, tell each other their logs. The stars become known as if explored (without the risk). Nothing heard is written into a log, so it is not passed on. Each side is told which stars it learned of.
- **Standing order `quarantine`** (off by default): the player's own fleets do not leave a star where a colony of theirs is sick. Checked after the turn's orders, before movement.
- **Views:** a player sees their own plagues, delays and chances. Nobody sees that a colony has a plague waiting to break out, not even its owner.
- **AI:** cowardly forbids landing, cautious and balanced once a colony is sick, aggressive shoots. Balanced and aggressive make plagues and send scouts, or small armed fleets where scouts were turned away. All use quarantine.

## 10h. Optional rule I: enhanced life support (`Plugin/starfall/blocks/holds.py`)

- **Research:** Life Support 2, 3 and 4 (15, 30, 60 EDP; each needs the one before), on the path Life support, with expanded technology too. New transports, also those that can settle barren planets, carry 2, 4 or 8 million people for the same 1 EDP. Like Controlled Environment, it counts at once at the colony that pays for it.
- **Production:** emigrants and those who come along for the bonus fill the ships one by one; the last may be part full. The bonus is counted on the emigrants, as always.
- **Who is where:** a group keeps the people in each transport (flag `loads`) as soon as one has more than one; the owner sees it, others see only ships. Merges join the lists; a split takes the fullest.
- **Landing** counts people, from the emptiest ship on; an empty transport is used up. Rule A's groups of 5 count people here, and transports with more than one aboard may be split in any number.
- **Losses:** which transport is lost is rolled when they are not all alike; everybody aboard dies (event `people_lost`).
- **AI:** all research level 2, and higher levels only while enough turns are left (30 and 40). They send away as many people as before, in fewer ships.

## 10i. Optional rule J: agriculture (`Plugin/starfall/blocks/produce.py`, "farms")

- **Research:** one technology for each type of planet: terran 25, sub-terran 35, minimal-terran 45, barren 55 EDP (the last needs Controlled Environment). Planets of that type hold 20 million more people.
- **Food:** a colony on such a planet earns (capacity − people) × 0.5 EDP more when it produces, but never more than half an EDP for each million who live there.

## 10j. Optional rule K: terraforming (`Plugin/starfall/blocks/terraform.py`)

- **Research:** sub-terran into terran 25, minimal-terran into sub-terran 35, barren into sub-terran 45 EDP (needs Controlled Environment). Not together with expanded technology, whose Climate Control does the same at once.
- **Work:** 60, for barren planets 90. A colony pays from its own income when it produces, at least 5 EDP to begin and at most 15 in all (22 for barren). Every turn the work goes on by all that has been put in so far: 60 takes 12 turns with 5 EDP, 6 with 10, 4 with 15. It rests while somebody else holds the colony, and is lost with the colony.

## 10k. Optional rule L: trade (`Plugin/starfall/blocks/trade.py`, `prizes.py`)

- **Traders:** small 6 EDP with room for 3, medium 10 and 6, large 18 and 12. Unarmed, not tied to command range, 1 slower than the player's other ships (at least 1); a fleet with a trader goes at its speed.
- **Known stars only:** a fleet with a trader goes only to stars its player has explored or been told about. Traders alone explore nothing where they are stopped on their way.
- **Order `trade`** (fleet_id, stops): two stars; the fleet goes to and fro by itself until it gets a move order.
- **Cargo:** food from terran planets (1 for 4 million people), sells for 1 on sub-terran, 2 on minimal-terran and barren; metals from mineral-rich planets (1 for 2 million), sell for 2 where there are factories, else 1; goods from factories (1 each), sell for 2 where there are none. 1 more from 6 units on. A market buys 1 of each kind for 3 million people. Markets are fresh every 4 turns.
- **Abroad:** with players met. A colony of another race pays from 2 less to 3 more, by dice for each colony and cargo, anew every 4 turns and known on arrival. The owner of the market earns 1 EDP for 2 units.
- **Overcrowded planets** (rule M) pay 2 more for food, terran ones too, and sell none.
- **Money** goes to the colony where the trader sells at home, or is carried to the next own colony, and is part of its next production.
- **Fleeing** (before ship combat): the hosts of a trader on its route leave it alone. Where any other armed enemy is, traders leave as in a retreat; those in a mixed fleet leave it. Each warship of the traders' player keeps one enemy warship busy, the strongest first. Each other one that can move, the weakest first, has one try at one trader: a roll of 1 to 3 on a six-sided die catches it, 1 more for each point of speed it is faster (always 1 to 5).
- **Standing order `prizes`** (empire or fleet): `fire` (default) shoots at the trader caught, as in a round of combat; a miss lets it go on. `capture` makes it heave to, if the player has a colony to take it to.
- **Escort:** one warship goes with each captured trader to the player's nearest colony, at the trader's speed, not tied to command range. It takes no orders, does not fight, and counts for no battle, siege or conquered planet. Where an enemy warship is, it flees like a trader, and the trader can be taken from it. At the colony the trader and its cargo belong to the player, and its money goes to the colony.

## 10l. Optional rule M: overcrowding (`Plugin/starfall/blocks/produce.py`, "crowding")

- People over a planet's limit do not die. They earn nothing, and the colony earns 1 EDP less for every 2 million of them. They go on growing in number.
- They do not count for the victory with 500 million people.
- **Collapse** ("collapse"): a colony that still has twice as many people as its limit, or more, at the end of its production keeps only 3 million (terran), 2 (sub-terran), 1 (minimal-terran) or nobody (barren: the colony is gone). Emigrants have left before, and farming researched in the same production counts. Factories and defences stay where people are left. A colony held by an enemy collapses too, at twice the limit its owner's technology gives it; both players are told. Between two productions nothing happens.
- Games begun before this rule go on without it.

## 10m. Optional rule N: ship speeds; scattering (`Plugin/starfall/blocks/travel.py` "pace", `prizes.py`)

- **Speeds:** scouts 1 faster than the player's speed, transports 1 slower (at least 1). A fleet goes at the speed of its slowest ship.
- **Standing order `flee`** (empire or fleet; with rule L or N): `together` (default) or `scatter`. It applies to traders and transports where others have more warships than the player. Both then flee before combat, as traders do; without the order, transports stay as they always did.
- **Scattering:** a fleet breaks up into at most 6 parts, which leave in different directions, to different colonies of the player as long as there are enough. Cargo, money and people stay with their ships. A warship that misses one gets no other try at it. Transports caught are shot at, not captured. The fleet that carries a capital does not scatter.

## 10n. Patrol boats, gunboats and monitors

In every game. Warships of class 1, 2 and 3 for 4, 10 and 20 EDP, each available with the corvette, cruiser or dreadnought. They never leave their star (split them off to move the rest) and never withdraw. When other ships of their fleet do, they stay behind as a fleet of their own. Games begun before this rule go on without them.

## 10o. Optional rules O to U

Each has its rules, and what measured games say, in a document of its own:

- **O wormholes and ruins, P jump gates** (brings O), **Q interdiction** (`passages.py`, `interdict.py`): `gates-experiment.md`
- **R cloaking and sensors** (`cloak.py`): `cloaking-experiment.md`
- **S star harvesting and habitats** (`harvest.py`, `habitat.py`): `harvest-experiment.md`
- **T foresight and deception** (`foresight.py`, `illusions.py`): `foresight-experiment.md`
- **U boats and carriers** (`boats.py`): `carriers-experiment.md`

## 10f. Capture the Flag (`engine/capital.py`)

Creation option. Counts as a way to win for a game with no turn limit.

- **Capitals:** in the standard start each player gets a new yellow star (Arxa, Belcor, Cindra or Dorvane, by entry point) placed toward the map centre from their entry point, at least 1.5 units from any star and outside clouds, with one terran planet (capacity 60) and a 20 million colony they have explored. These stars are kept in `game.extras["extra_stars"]` and added to the map by `gamemap.for_game`. In the quick start the home colony is the capital.
- **Moving it:** `load_capital` (fleet_id), at the start of the turn: the fleet must be at the capital star with a transport. `land_capital` (fleet_id, planet), at the end of the turn after landings: one of your own, unconquered colonies at the fleet's star becomes the capital. While it travels, orders to move, reorganize or land colonists are refused for every other fleet unless you have Unlimited Ship Communication. The carrying fleet cannot be reorganized or land colonists.
- **The fall:** checked at the end of the turn, after disasters. A capital colony that is conquered (held at the end of the turn), gone or no longer yours, or a carrier fleet that is gone or has no transport, eliminates the player. Their colonies become neutral at once. Their fleets become neutral, keep the route they are on, then stay. Neutrals defend but never produce, attack or score; anyone can conquer their colonies.
- **Winning:** checked with the other ways to win; when exactly one player's capital stands, that player wins (reason "victory", reached "last_capital"). Last human standing does not apply.
- **AI:** keeps a warship fleet at its own capital and attacks enemy capitals before other colonies. It never moves its capital.

## 10c. Optional rule G: racial advantages (`engine/advantages.py`)

Off by default. Each race carries one advantage; Humans have none.
- **Beavers:** own Industrial Technology from the start; factories always cost 3 EDP.
- **Bwbach:** their own colonies hold more: red and orange stars +10 million, yellow +5. Another player's colony on the same planet holds the normal amount.
- **Alp:** terran planets grow by population/4. Every other type counts one type worse for growth and settling: sub-terran does not grow, minimal-terran needs CET transports, barren can never be settled. Capacity, industry and points use the real type.
- **Badgers:** fire first in every barrage round (ship battles and colony attacks, attacking or defending); what they destroy does not fire that round.
- Your own advantage shows in Players; another player's once you have met them. AIs are tuned lightly per race.

## 10b. Scoring and the end of the game (`engine/scoring.py`)

- **Points:** 3 per controlled terran planet, 1 per sub-terran, 0 otherwise. A player controls a planet when: (a) their colony is on it, even with enemy ships there; (b) they hold it conquered and have a warship at the star; (c) it is empty and they have any ship at the star; (d) it is empty, they have a colony on another planet of the star, and no enemy ships are there.
- **Standings:** points, then own population (colonies nobody holds conquered); equal on both share the place. An empire an AI plays or that is frozen is scored with a note; removed and eliminated empires score 0.
- **Game length:** 44 to 999 turns, or no turn limit. Production never stops in a game with no turn limit.
- **Ways to win** (rule H, creator's choice, any game; for games with no turn limit see below): control a number of terran planets; two thirds of those the map's stars can be expected to have by their colors, rounded, at least 3: 10 on the original map (`Server/board/rules.py`, `terran_goal`; games from before 2026-12-29 keep 10); 500 million of your own people (with rule M, only those who have room). Checked at the end of every turn, after elimination. Two or more at once: the standings decide among them. **Last human standing** is always one of them in a game with two or more people. A shielded colony cannot be conquered without rule D, so last human standing and Capture the Flag may never decide a game: with no turn limit it needs one of the other ways to win, or rule D (`Server/board/settings.py`, `endless`). If only one person is there when a game with no turn limit starts, it needs another way to win, or it does not start.
- **The game ends** at the last turn (standings), when a way to win is reached, when one human is left (that human wins; not in a solo game), when no human is left (standings), or when an admin ends it (standings).
- During the game each player sees only their own score, without planets at stars they have not explored (a fleet with "do not explore" may be at one; the points would tell what is there). Those planets still count for winning and for the final standings; at the end everyone sees the full standings with every empire revealed.

## 11. Alliances and diplomacy (game option)

Off by default; the creator can turn it on. The message board (public and private messages) is always available. There is no trading of EDP, techs or planets in v1. AI players never ally and ignore messages.

When alliances are allowed:

- **Forming.** One player proposes an alliance and the other accepts. The proposal names the warning period for breaking it: 1 to 5 turns. The alliance starts at the next turn.
- **Effects.** Allied ships never fight each other and don't stop each other's movement. Allies share vision: each sees everything the other sees. Colonies stay separate, and a player may not land on an ally's planets.
- **Breaking.** Either side may break the alliance. It ends after the agreed warning period.
- **Winning.** The creator chooses at game creation:
  - (a) individual scoring: allies cooperate, and one player still wins;
  - (b) an alliance can win together on combined points.


## 12. Real-distance movement (replaces the counting of steps above)

- **Space.** Stars, entry points and clouds have real coordinates. One unit is the distance between neighbouring spaces on the original board; (0, 0) is the center of the map, east and north are positive. A fleet has a position, and when it is at a star it also records the star's name.
- **Movement.** A fleet travels up to `speed` units per turn along its route, a polyline of waypoints. The default route is the shortest path that does not cut through a cloud (straight when nothing is in the way). A player may add waypoints. A fleet entering the map spends 1 unit of its first move getting on. A fleet that runs out of movement stops partway along the line, in transit.
- **Clouds.** A fleet that would run into a cloud stops at its edge. A fleet that starts its turn at the edge or inside a cloud moves at most 1 unit that turn.
- **Stars and enemies.** A star's zone is a disc of radius 0.5. Ships fight only at stars. A fleet whose path enters the zone of a star where an enemy is present at that moment stops at the star (simultaneous arrivals both stop). A fleet that reaches its destination star snaps to the star. Passing a star with no enemy there does nothing. The moment a fleet enters a zone is its distance along the route divided by its speed.
- **Command range.** Distances are real: 8 units (12 with Extended Ship Range, 16 with Advanced Ship Range), measured from own colonies and the entry point. A move whose end-of-turn positions leave range is rejected.
- **Retreat.** Withdrawing ships go together to a point 1 unit from the star, directly away from the retreating player's nearest colony (or entry point), nudged in 30 degree steps if that spot is inside a cloud or a star's zone. They then head for the nearest own colony other than the star left, else the nearest star other than it.
- **Sightings.** A colony owner is told about enemy fleets that stop or arrive at a star holding their colony.
