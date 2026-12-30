// The help: short how-to topics, each tagged with what the reader must be allowed to do to see it.
// Bodies are our own trusted HTML (rendered with {@html}); `{session}` becomes the idle sign-out time.

/** Who may see a topic: anyone (even signed out), a role, or only on a dev server. */
export type Need = 'anyone' | 'join' | 'view' | 'creator' | 'admin' | 'dev';
/** A game option a topic is about; the in-game help leaves it out when the game does not use it. */
export type Option = 'capture_the_flag' | 'disasters' | 'bioweapons' | 'expanded_tech' | 'G_racial_advantages' | 'I_life_support' | 'J_agriculture' | 'K_terraforming' | 'L_trade' | 'M_overcrowding' | 'N_ship_speeds' | 'O_wormholes' | 'P_jump_gates' | 'Q_interdiction' | 'R_cloaking' | 'S_harvesting' | 'T_foresight' | 'U_carriers' | 'V_sensor_buoys' | 'W_resistance';

/** Where a topic applies: the local server (our own sign-in) or AWS (Cognito, subscriptions). Unset: both. */
export type Mode = 'local' | 'aws';

export type Topic = { id: string; section: string; title: string; need: Need; game?: boolean; option?: Option; mode?: Mode; body: string };

export const SECTIONS = ['Getting started', 'Games', 'Playing', 'Production and research', 'Fighting', 'Other players', 'Creating games', 'Star maps', 'Themes', 'Admin', 'Test server'] as const;

export const TOPICS: Topic[] = [
	// ---- Getting started ----
	{ id: 'about', section: 'Getting started', title: 'What Sun Barons is', need: 'anyone', game: true, body: `
<p>Sun Barons is a turn-based game of exploring, settling and conquering a star cluster, for 2 to 4 empires (people or AI) on the standard map, and up to 12 on larger maps.
Everyone gives orders for the same turn; when all have ended their turn (or the turn's time limit runs out) the server plays it out and shows what happened.</p>
<p>You score by holding good planets: <b>3 points</b> for each terran planet you control and <b>1</b> for each sub-terran one. The game ends after its last turn,
or sooner if someone reaches a way to win the game's creator chose.</p>` },
	{ id: 'tutorial', section: 'Getting started', title: 'The tutorial: learn by playing', need: 'join', game: true, body: `
<p>The <b>Learn to play</b> box on the Games page has short practice games, one per lesson. Each is your own game against an AI that never moves, with no deadline:</p>
<ol><li><b>The basics:</b> read the map (star types, clouds, range), explore, split a fleet, move, settle a planet, plan production, end turns.</li>
<li><b>Battles:</b> put warships together, take an enemy outpost, read the battle report, hold what you took.</li>
<li><b>Research:</b> see the technologies, pay for one at production, and use it.</li>
<li><b>Standing orders:</b> decide how your fleets fight when you are not there, for the empire and for one fleet.</li></ol>
<p>A box on the map says what to do next and the place to do it glows. A wrong tap is explained (and a wrong move undone), and End turn waits until the turn's steps are done.
Hide the box with <b>Hide</b> to see the map. <b>Continue</b> picks up where you left off; <b>Start again</b> (or <b>More → This game → Restart the tutorial</b> in the game) begins the lesson anew.
When a lesson is done you can keep playing that game as long as you like.</p>
<p><b>No account yet?</b> Press <b>Try the tutorial</b> on the sign-in or Help page. You play as a guest: the lessons only, kept in this browser
until a week after you last play. <b>Create an account</b> from the Lessons page while still a guest and your lessons move to it.</p>` },
	{ id: 'account', section: 'Getting started', title: 'Your account', need: 'anyone', mode: 'local', body: `
<ul>
<li><b>Create an account</b> on the sign-in page: a <b>user name</b> (what you sign in with), an optional <b>display name</b> (what other players see), your email and a password of 8 or more characters.</li>
<li>Change your display name, art set, text size or password on the <b>Account</b> page (top right).</li>
<li><b>Passkeys:</b> on the Account page, <b>Add a passkey</b> (give it a name, like "my phone"), then sign in with <b>Sign in with a passkey</b>: your phone, fingerprint, face or security key instead of the password, which still works. Add one per device; <b>Remove</b> one you no longer use. Passkeys work only at a secure address with the server's name in it, not at a bare number like 192.168.1.5.</li>
<li>You are signed out after {session} minutes without activity. Orders you have made are kept.</li>
<li>A new account can join games. An admin can let you see other games in play, or create games.</li>
<li><b>Delete my account</b> (Account page, with your password) removes your account at once. Your games in play are given up and you appear as "former player" in finished games, chat and public maps. An account with no sign-in for 6 months is deleted the same way. A game that has not started within 30 days is deleted, and so is a finished game 90 days after it ends (with its chat); a game's Details page shows the date.</li>
</ul>` },
	{ id: 'account-aws', section: 'Getting started', title: 'Your account', need: 'anyone', mode: 'aws', body: `
<ul>
<li><b>Sign in</b> or <b>Create an account</b> on the sign-in pages: with a user name and password, a passkey, or your Google or Facebook account. A guest who signs in keeps their lessons.</li>
<li>Change your display name (what other players see), art set, text size or password on the <b>Account</b> page (top right). If you sign in with Google or Facebook, your password is theirs.</li>
<li><b>Passkeys:</b> on the Account page, <b>Add a passkey</b>, then choose the passkey on the sign-in page: your phone, fingerprint, face or security key instead of the password. <b>Remove</b> one you no longer use.</li>
<li>You stay signed in on this device until you press <b>Sign out</b> (or for 30 days without a visit).</li>
<li>A new account can join games and create them (free accounts: one new game a week; see "Subscriptions").</li>
<li><b>Delete my account</b> (Account page) removes your account at once; if you signed in more than 15 minutes ago, you sign in once more first. Your games in play are given up and you appear as "former player" in finished games, chat and public maps. An account with no sign-in for 6 months is deleted the same way. A game that has not started within 30 days is deleted, and so is a finished game 90 days after it ends (with its chat); a game's Details page shows the date.</li>
</ul>` },
	{ id: 'subscription', section: 'Getting started', title: 'Subscriptions', need: 'join', mode: 'aws', body: `
<p>Playing is free. A subscription gives:</p>
<ul><li><b>real-time games</b> (turns of 1 to 15 minutes): every player in one needs it, to create or to join;</li>
<li><b>more games:</b> free accounts create one new game a week (counted from the last one; a deleted game still counts; lessons do not). The Games page shows <i>Your next free game</i> and waits until then;</li>
<li><b>your own star maps and themes</b> (save, upload, share);</li>
<li><b>big games:</b> more than 6 players, or maps of 200 stars or more;</li>
<li><b>more AI players</b> than 3 in a game.</li></ul>
<p>Only a game's creator needs it for these: anyone can join their games. Something that needs it opens a box saying so.
The <b>Subscribe</b> page (link on the Games and Account pages) says more, and has the price once they are on sale.
Payments go through FastSpring. It renews by itself each year only if you ticked <i>Securely save payment details</i> in the checkout; before each renewal FastSpring then reminds you by email, and a message from the admins 45 and 15 days ahead. If not, one tells you 30, 15 and 7 days before it is up, and on the day. Cancel at any time on its page (link on the Account page), and you keep the subscription to the end of the year you paid for.</p>` },
	{ id: 'install', section: 'Getting started', title: 'Put it on your phone or tablet', need: 'anyone', body: `
<p>Sun Barons works in the browser, and can also be installed like an app:</p>
<ul><li><b>iPhone or iPad (Safari):</b> Share → <i>Add to Home Screen</i>.</li>
<li><b>Android (Chrome):</b> menu ⋮ → <i>Install app</i> (or <i>Add to Home screen</i>).</li>
<li><b>Desktop (Chrome or Edge):</b> the install icon in the address bar.</li></ul>
<p>If the connection drops during a game, your orders wait on the device and are sent when it comes back.</p>` },

	// ---- Games ----
	{ id: 'lobby', section: 'Games', title: 'The games list', need: 'join', body: `
<p>The <b>Games</b> page lists <b>your games</b> (with <span class="due">your move</span> when the turn waits for you) and <b>open games you can join</b>. On the web site, a player without a subscription finds the real-time games in a list of their own above the others, <b>games you need a subscription to join</b>.
<b>Play</b> opens a game; <b>Details</b> shows its seats and settings, and <b>Settings</b> opens them right in the list. If its creator wrote a description, the list has the first line; <b>Details</b> has all of it. Each game shows its turn time limit and, once running, ⏱ the time left in the turn.</p>
<p>The lists and <b>Learn to play</b> start folded, with the number of games in the heading: press a heading to open or fold it. The page remembers what you opened on this device. The heading of <b>your games</b> also says how many are waiting on your move.
Each list with more than one game has a <b>Filter…</b> button (it shows how many filters are set) and a <b>Sort</b> choice.
The filters: name, turn time (real time, multi-day or none), creator, made by (quick games by Sun Barons, solo games against AIs, or a player),
seats, <i>open seats</i> (open games), <i>state</i> (your and other games), <i>waiting for my move</i> (your games), AI players or people only,
scenario, length, kind of map (standard, real stars, generated, a player's), map, public or invitation only, Capture the Flag and disasters.
Press a filter to open its choices and tick as many as you like: the list keeps the games that match any of them. For the games that are not finished, tick <i>not started</i> and <i>in play</i> under <i>state</i>. With nothing ticked, a filter lets every game through. <i>Open seats</i> takes one number, the fewest you want.
A filter shows only when the list has something to choose between. <b>Sort</b> orders by creation date, name or creator, and for games under way
by when they started, when their last turn was played, or the time left in the turn. <b>Clear filters</b> keeps the order. Each list's filters and order stay as you left them on this device, until you change them; the heading says so when some games are hidden (<i>2 of 5</i>).</p>
<p>Finished games stay in the list for 90 days after they end, then are deleted with their chat (the game's <b>Details</b> page shows the date).</p>
<p><b>Announcements</b> at the top tell you when a game starts, when it is your turn and when a game ends. <b>Dismiss</b> clears one. A message or warning from the admins, or their answer to your feedback, shows at the top of every page until you press <b>Got it</b>. The <b>Messages</b> page (link at the top right) keeps what the admins wrote to you, and the current announcements for everyone, with filters by type, new or read, and date.</p>` },
	{ id: 'join', section: 'Games', title: 'Join a game', need: 'join', body: `
<ol><li>Open the game's <b>Details</b>. <b>Show the map</b> there shows its stars, clouds and numbered entry points.</li>
<li>At a free seat, pick your race (or play as Humans with your own name and color) and entry point, if the game lets you choose.</li>
<li>Press <b>Take this seat</b>. You can change your choice (<b>Save my choice</b>) or <b>Leave this game</b> until it starts.</li></ol>
<p>The game's <b>description</b>, if its creator wrote one, is on the Details page too. Read it before you join. If it changes before the start, you get an announcement. Inside the game it is with the game's settings.</p>
<p>In a game where <i>players may share a race</i>, a race someone has already picked is still open to you; you then play by its rules under your own title and color.
Seats marked <i>invite</i> are kept for one user. Your race and entry point stay hidden from the others until you meet in the game.
The game's creator starts the game, or it starts by itself when every seat is taken if the creator chose that; you get an announcement when it does.</p>
<p><b>Real-time games</b> (turns of minutes) that start by themselves need everyone there. After you take a seat, keep Sun Barons open, on any page: a strip at the top shows how many seats are taken,
and a box (and the browser tab's title) tells you when the game starts. Whoever is not on the site when the last seat is taken, or has not touched the page for half an hour, loses their seat and gets an announcement; the game waits for someone else.</p>` },
	{ id: 'record', section: 'Games', title: 'Your record', need: 'join', body: `
<p>The <b>Account</b> page shows how you have done, separately for games against people and solo games: games, wins, losses, points in all and on average, and your average place.</p>
<ul><li>If you resign, or are removed for missing the time limit, the game counts as lost at once. If the creator lets you back in, that is taken back.</li>
<li>Points and places are counted only for games you played to the end.</li>
<li>Lessons do not count, nor games that are deleted before their end or ended by an admin.</li>
<li>Before a game starts, its <b>Details</b> page shows for everybody who joined how many games against people they have played, won and left. Once it has started, nobody sees that.</li></ul>` },
	{ id: 'invite-link', section: 'Games', title: 'Invite a friend', need: 'join', body: `
<p>Once you have a seat in a game that has not started and still has open seats, its <b>Details</b> page has <b>Invite a friend</b>:
<b>Copy invitation link</b> (then paste it into an email or message), <b>Share…</b> on phones and tablets, or <b>Email…</b>.
The link opens the game; a friend without an account signs in or registers there and comes straight back to it.</p>
<p>In an <i>invitation only</i> game the link carries a code that lets whoever has it take an open seat. The game's creator can make a
<b>New link</b> (links already sent stop working) or <b>Turn the link off</b>, so that only invited players can join.</p>
<p>If the creator of a game <b>invites you</b>, you get an announcement, and the game is among those you can join. More players can be invited than there are seats: the first to take the open seats get in, and the others are told when the game starts without them.</p>
<p>Creators find players by the beginning of a user name or display name. If you do not want to be found, turn that off under <b>Being invited</b> on the <b>Account</b> page.</p>` },
	{ id: 'others', section: 'Games', title: 'Other games in play', need: 'view', body: `
<p>You may see games you are not in: they are listed under <b>Other games</b> on the Games page. <b>Details</b> shows the seats, settings and turn.</p>` },

	// ---- Playing ----
	{ id: 'screen', section: 'Playing', title: 'The game screen', need: 'join', game: true, body: `
<ul><li><b>Top bar:</b> your race, the turn, your ships' speed and range, a 📣 count of announcements, whether your orders are saved, and <b>End turn</b>.</li>
<li><b>Map:</b> drag to move. To zoom, use the <b>+</b> and <b>−</b> buttons on the map, the scroll wheel of your mouse, or pinch with two fingers on a touch screen. The <b>⤢</b> button shows the whole map; <b>⇄</b> flips it (see <i>Flip the map</i>). <b>⌖</b> finds a point by its coordinates (see <i>Find a coordinate on the map</i>). Tap a star to see what you know about it.</li>
<li><b>Panels</b> (on a phone, drag the bar at the bottom up): Fleets, Colonies, Stars, Research, Chat, History, and More. <b>More</b> has four sections, <b>Score</b>, <b>Standing orders</b>, <b>Players</b> and <b>This game</b>; they start closed, and a press on a section's title opens or closes it.</li></ul>` },
	{ id: 'turn', section: 'Playing', title: 'Orders and ending your turn', need: 'join', game: true, body: `
<p>Every order you give is <b>saved by itself</b> (the top bar says <i>Orders saved</i>); there is no send button. Change your mind as often as you like until the turn is played.</p>
<p>When you are done, press <b>End turn</b>. The turn is played when everyone has ended it, or when its time limit runs out.
If you gave no orders at all and a fleet could take some, you are asked first, in case the click was a slip.
The ⏱ at the top shows the time left: minutes and seconds in a real-time game, days and hours in others (it is also on the Games page).
<b>If you miss the time limit</b>, the creator chose what happens: either you leave the game and your empire is handled as they chose (an AI, frozen or removed),
or your turn is just skipped (played as if you had ended it without orders; your standing orders still act). Press ⚙ to see this game's settings.</p>
<p>A fleet keeps going toward its destination on later turns without new orders.</p>` },
	{ id: 'move', section: 'Playing', title: 'Move a fleet', need: 'join', game: true, body: `
<ol><li>Tap your fleet on the map, or in the <b>Fleets</b> panel.</li>
<li>Tap the star to go to and press <b>Send '<i>fleet</i>' here</b>. Shortcut: right-click the star (computer) or long-press it (touch screen).</li></ol>
<p>The planned route is drawn on the map, with the number of turns. The fleet's card in the <b>Fleets</b> panel shows this turn's orders next to its ships; the buttons above the list show only the fleets that <b>need orders</b>, or only those that have them (a fleet still on its way has). <b>Stay here</b> marks a fleet you want to leave where it is, so it no longer counts as needing orders until you send it somewhere. <b>Undo</b> takes back a new move; <b>Stop here</b> makes the fleet hold.</p>
<ul><li><b>Speed</b> (top bar) is how far ships go each turn. Research raises it.</li>
<li><b>Range:</b> ships other than scouts must end each turn within range (top bar) of one of your colonies or your entry point. The circles on the map show it.</li>
<li>A fleet can only be given a new destination while it is at a star (until you research Unlimited Ship Communication).</li>
<li><b>Clouds</b> (the shaded shapes) stop a fleet at their edge, and ships starting in or next to one move only 1 unit that turn.</li>
<li>A fleet that passes a star where an enemy is stops there.</li></ul>` },
	{ id: 'explore', section: 'Playing', title: 'Explore stars', need: 'join', game: true, body: `
<p>A fleet that <b>stops</b> at a star you have not explored finds out its planets (a star's planets are rolled at random the first time anyone explores it, then stay the same for everyone). Exploring is risky for scouts and transports:
each may be lost on a roll of 1 in 6, unless one of your warships is there too.</p>
<p>The <b>Stars</b> panel lists every star: explored or not, its planets, who has colonies there, and which have room to settle.
Tap a name to show it on the map.</p>` },
	{ id: 'colonize', section: 'Playing', title: 'Settle a planet', need: 'join', game: true, body: `
<ol><li>Bring a fleet with transports to the star (each transport carries 1 million colonists).</li>
<li>Select the fleet. In its <b>Colonize</b> box pick the planet and how many colonists, then press <b>Colonize</b>.</li>
<li>To settle several planets of the star in one turn, land some on one planet, then pick the next planet for the transports that are left.</li></ol>
<p>Colonists land at the end of the turn, after exploring and fighting. If the fleet arrives this turn, choose <i>Best terran found</i> (or one of the other "best" choices) to land on the best planet it discovers.</p>
<ul><li>Terran planets grow fastest and score 3 points; sub-terran grow slower and score 1; minimal-terran and barren don't grow.</li>
<li>Barren planets need the Controlled Environment technology, and transports built after you have it.</li>
<li>People over a planet's capacity die at the end of the turn.</li></ul>` },
	{ id: 'fleets', section: 'Playing', title: 'Split, merge and rename fleets', need: 'join', game: true, body: `
<p>Select a fleet and press <b>Manage fleets here…</b>. Every fleet at that star is a column: drag ships between them, or tap ships and then tap a column.
Drop them on <b>+ New fleet</b> to split some off. Press <b>Apply now</b>: the change takes effect at once, so the new fleets can be sent straight away. To give a fleet another name, change it at the top of its column, or press <b>Rename</b> in the fleet's orders. No two of your fleets can have the same name.</p>
<p>You can have at most 15 fleets.</p>` },
	{ id: 'colonies', section: 'Playing', title: 'Your colonies', need: 'join', game: true, body: `
<p>The <b>Colonies</b> panel lists each colony: population, factories, defenses, and when it next produces.
A colony shown <span class="err">held by</span> someone has been conquered; take it back by bringing warships to its star.</p>` },
	{ id: 'history', section: 'Playing', title: 'What happened last turn', need: 'join', game: true, body: `
<p>When a turn has been played, a window tells what happened in it. If you were away for several turns, it has all of them, the latest first. <b>Dismiss</b> closes it. It does not open for a turn in which nothing happened, or in the lessons.</p>
<p>Ships and colonies you lost are at the top, in a red frame. Below them are smaller losses: people, factories, missile bases, parts of a swarm and sensor buoys.</p>
<p>The <b>History</b> panel keeps each turn's report (press a turn to open it): moves, exploring, battles, landings, production and news of other players. Your losses are marked there too.</p>` },
	{ id: 'score', section: 'Playing', title: 'Score and winning', need: 'join', game: true, body: `
<p><b>More → Score</b> shows your own points. You control a planet when your colony is on it, when you hold it conquered with a warship at its star,
or when it is empty and you have ships there (and no enemy is there, if you only have a colony on another planet of that star).</p>
<p>The game ends at its last turn, when someone reaches a way to win, or when only one person is left playing. Then everyone sees the full standings.</p>` },
	{ id: 'leave', section: 'Playing', title: 'Resign or send feedback', need: 'join', game: true, body: `
<p><b>More → This game → Resign…</b> leaves the game; your empire is handled as the creator chose. You can still look around and read the chat. The creator may let you back in.</p>
<p><b>More → This game → Feedback…</b> sends a bug report, an idea or a rules question to the admins. Outside a game, use <b>Feedback</b> at the top of any page.</p>` },

	// ---- Production and research ----
	{ id: 'production', section: 'Production and research', title: 'Production', need: 'join', game: true, body: `
<p>Each colony produces <b>every 4 turns</b>, counted from the turn it was settled. When some are due, a banner shows and the <b>Production</b> dialog opens. It has a section for each colony, closed at first, that says how much is allocated, as in <i>18 out of 25 allocated</i>. Tap it to open it. Colonies with nothing to spend are only named below.
Each colony gets <b>Excess Domestic Product (EDP)</b>: 1 per million people and 1 per factory (doubled on a mineral-rich planet). It spends only its own EDP; what is left is lost.</p>
<ul><li><b>Buy hardware:</b> <b>ships</b>, which appear at the colony's star, and <b>installations</b>: factories (more EDP), missile bases and planet shields (defense).</li>
<li><b>Research:</b> the same paths as on the Research panel. Tap a technology marked ○ or ◐ and type how much EDP to put into it. <b>Max</b> puts in all the colony has left, but no more than the technology still needs. You can split the EDP between several.</li>
<li><b>People and projects:</b> <b>emigrants</b> leave in new transports (1 EDP each) at that star, ready to settle elsewhere. Every 3 emigrants bring 1 extra person, up to the limit shown. What some rules of a game add, such as terraforming, is here too.</li></ul>
<p><b>⌖ Map</b> beside a colony puts the dialog aside and marks the colony's star, so that you can look around it. <b>Back to production</b> brings the dialog back as you left it.</p>
<p>You can also drag the dialog by its title (or press the arrow keys on its <b>✥</b> button) to see what is under it. The map can then be used while the dialog stays open. <b>Put back</b> returns it to the middle.</p>
<p>You need not finish at once: <b>Save and close</b> keeps what you entered, on this device, until the turn is played. <b>Continue production…</b> above the fleets opens it again, and <b>Discard changes</b> drops it. Only what you submit counts.</p>
<p>Press <b>Submit production</b> when you are done. You are asked first if EDP would be lost; you can change it until the turn is played. A colony with no plan puts its EDP into the research it paid for last.</p>` },
	{ id: 'coordinates', section: 'Playing', title: 'Find a coordinate on the map', need: 'join', game: true, body: `
<p>Reports give places between the stars as coordinates, as in <i>(−4.3, 7.5)</i>. To see where that is:</p>
<ol><li>Press <b>⌖</b> on the map.</li>
<li>Type the two numbers and press <b>Show</b>. Circles shrink onto the point.</li>
<li>To take the circles away, press <b>⌖</b> again, then <b>Clear</b>.</li></ol>
<p>Distances and speeds are in the same units: from <i>(0.0, 0.0)</i> to <i>(0.0, 3.0)</i> is 3 units, and a fleet with speed 3 goes that far in one turn.</p>` },
	{ id: 'flip', section: 'Playing', title: 'Flip the map', need: 'join', game: true, body: `
<p>The <b>⇄</b> button on the map opens a small menu: <b>Left–right</b>, <b>Top–bottom</b> and <b>Diagonal</b> each flip the map once more, and you can combine them, which also turns it. <b>As it was</b> goes back. A diagonal flip makes a wide map tall, for a phone held upright.</p>
<ul><li>Names stay upright and read from left to right.</li>
<li>Only you see it. It is kept for this game on this device, and the ⇄ button is highlighted while the map is flipped.</li>
<li>Others may see the map another way round: in chat, use the names of stars and the numbers of entry points rather than "top left".</li></ul>` },
	{ id: 'opening', section: 'Production and research', title: 'The opening purchase', need: 'join', game: true, body: `
<p>In some games you spend 25 EDP on ships before turn 1. A dialog asks for it; the total must not go over 25.</p>` },
	{ id: 'research', section: 'Production and research', title: 'Research', need: 'join', game: true, body: `
<p>The <b>Research</b> panel shows every technology: ✓ owned, ◐ being paid for, ○ available, ✕ needs another first. Each path is a section to open and close. Tap a technology to see what it does and costs.</p>
<p>Pay for research in the Production dialog. Your colonies <b>share research</b>: what any of them pays for a technology adds up, and once it is paid in full your whole empire has it.
The game's creator can switch this rule off (press ⚙ to see); then progress belongs to the colony that paid it, and the first one to pay a technology in full gives it to all.</p>
<p>Research has these paths. Each goes level by level: owning one technology of a level opens the next level of the same path.</p>
<ul><li><b>Ship speed:</b> faster fleets.</li>
<li><b>Warships:</b> bigger warships and better weapons.</li>
<li><b>Defense:</b> missile bases and planet shields.</li>
<li><b>Industry:</b> better factories.</li>
<li><b>Shipboard:</b> how far from your colonies ships may go (8 at first, 12 with Extended Ship Range, then without limit), and orders to ships on their way.</li>
<li><b>Life support:</b> Controlled Environment, to settle barren planets.</li></ul>
<p>Some rules of a game add more to them, or more paths.</p>` },
	{ id: 'expanded', section: 'Production and research', title: 'Expanded technology', need: 'join', game: true, option: 'expanded_tech', body: `
<p>This game uses the expanded research tree. Corvettes need research first, and carriers for patrol boats can be researched.
Mega missile bases defend colonies; climate control makes a planet one class better, at once (25 EDP).</p>` },

	// ---- Fighting ----
	{ id: 'combat', section: 'Fighting', title: 'Battles', need: 'join', game: true, body: `
<p>Ships fight only at stars. When your warships meet another player's ships at a star, there is a battle.
It goes in rounds; after each one a side may withdraw by its standing orders. The History panel shows every round.</p>
<p>Scouts and transports cannot fight; they withdraw with their side.</p>` },
	{ id: 'points', section: 'Fighting', title: 'Offense, defense and damage', need: 'join', game: true, body: `
<table><thead><tr><th>Warship</th><th>Offense</th><th>Defense</th><th>Points in all</th><th>Hit on a roll of</th></tr></thead><tbody>
<tr><td>Corvette, patrol boat</td><td>3</td><td>1</td><td>4</td><td>1 or 2</td></tr><tr><td>Cruiser, gunboat</td><td>10</td><td>3</td><td>13</td><td>1 to 3</td></tr>
<tr><td>Dreadnought, monitor</td><td>22</td><td>10</td><td>32</td><td>1 to 4</td></tr></tbody></table>
<ul><li><b>Offense:</b> each point is one shot in every round, with a six-sided die. Small ships are harder to hit.</li>
<li><b>Defense:</b> each point stops one hit in every round, no matter who fired.</li>
<li><b>Damage:</b> each hit that is not stopped takes away one point, of offense or of defense, by chance. A ship without points is destroyed. Each point of damage also has a chance of 1 in 100 to destroy the ship at once.</li>
<li><b>Repairs:</b> at the end of a turn in which a ship was damaged, it gets back up to a quarter of its points. For the rest it must end a turn at a star with a colony of yours. The fleet's card shows damaged ships; split them off to send them home.</li>
<li><b>Missile bases</b> fight like corvettes, advanced ones like cruisers, mega missile bases like dreadnoughts. They cannot dodge: all are hit on 1 to 4. Damaged bases are whole again after the attack.</li>
<li><b>Scouts, transports and other unarmed ships</b> have one point. Scouts and survey ships are hit on a 1, the others on 1 to 3.</li>
<li><b>Improved Ship Weaponry</b> raises offense to 4, 13 and 28. <b>Improved Defense</b> raises defense to 2, 4 and 13.</li></ul>
<p>Your standing orders say how your ships divide their offense and their defense. Games begun before this way of fighting go on with the older battles.</p>` },
	{ id: 'boats', section: 'Fighting', title: 'Patrol boats, gunboats and monitors', need: 'join', game: true, body: `
<p>These are warships without engines for the way between the stars. They fight like the ship of their class, and never leave the star where they are built.</p>
<table><thead><tr><th>Boat</th><th>Fights like a</th><th>EDP</th></tr></thead><tbody>
<tr><td>Patrol boat</td><td>corvette</td><td>4</td></tr><tr><td>Gunboat</td><td>cruiser</td><td>10</td></tr><tr><td>Monitor</td><td>dreadnought</td><td>20</td></tr></tbody></table>
<p>You can build each as soon as you can build the ship it fights like. On the map they have a shield as their mark, unlike fleets that can move. They are not among your fleets: tap the shield or the star, and its card lists them under <b>Stationed here</b>, with their damage, their standing orders and <b>Manage fleets here</b>. If they are in a fleet with other ships, split them off to move the rest. When the other ships retreat from a battle, the boats stay and fight on.</p>` },
	{ id: 'carriers', section: 'Fighting', title: 'Carriers', need: 'join', game: true, option: 'U_carriers', body: `
<p>Carriers take patrol boats to other stars.</p>
<table><thead><tr><th>Carrier</th><th>Research</th><th>Cost</th><th>Patrol boats</th><th>Defense</th><th>Points in all</th></tr></thead><tbody>
<tr><td>I</td><td>30 EDP</td><td>12 EDP</td><td>10</td><td>3</td><td>13</td></tr><tr><td>II</td><td>50 EDP</td><td>24 EDP</td><td>20</td><td>10</td><td>32</td></tr>
<tr><td>III</td><td>75 EDP</td><td>36 EDP</td><td>30</td><td>15</td><td>48</td></tr><tr><td>IV</td><td>100 EDP</td><td>48 EDP</td><td>40</td><td>20</td><td>64</td></tr></tbody></table>
<ul><li><b>To load:</b> put patrol boats into the carrier's fleet with <b>Manage fleets here</b>. The fleet can leave if all its patrol boats have a place. Gunboats and monitors do not fit. If you move fewer boats than there is room for, you are asked whether to fill the carrier.</li>
<li><b>Leaving with room to spare:</b> if you send off a carrier that is not full, and patrol boats of yours without a carrier are at that star, you are asked whether to take them along.</li>
<li><b>To leave guards behind,</b> split patrol boats off at a star. To pick them up, merge them again.</li>
<li><b>In a battle or a siege</b> the boats launch by themselves and fight. The carrier fires at nobody.</li>
<li><b>Your warships screen the carrier.</b> While any of them fights at that star, its own boats included, the enemy cannot aim at the carrier. Only when the enemy has shots to spare, after firing enough to destroy every ship of the screen, do those go to the carrier. With no warship left, it is fired at like any other ship.</li>
<li><b>If the carrier is lost,</b> its boats are stranded where they are. If it retreats, the boats it has launched stay behind.</li>
<li><b>To others a carrier looks like a dreadnought,</b> and nobody sees the boats aboard, until they have launched.</li></ul>` },
	{ id: 'standing', section: 'Fighting', title: 'Standing orders', need: 'join', game: true, body: `
<p><b>More → Standing orders</b> sets how your whole empire fights: what to aim at, how each warship divides its offense and its defense, when to withdraw, whether to attack enemy colonies and for how long,
and whether to wreck your own factories before a colony falls. Press <b>Use these orders</b>.</p>
<ul><li><b>In battle:</b> aim at their strongest ships, at their weakest, or spread over all.</li>
<li><b>Each warship's offense:</b> it fires enough to destroy one ship and then at the next, or fires everything at one ship, or divides its fire evenly over all.</li>
<li><b>Each warship's defense:</b> it stops hits as they come, or is divided evenly among those who fire at the ship, or is used only against the strongest attacker.</li></ul>
<p>A selected fleet has its own <b>standing orders</b> box underneath; set one there to override the empire's orders for that fleet only.</p>` },
	{ id: 'conquer', section: 'Fighting', title: 'Attack and conquer colonies', need: 'join', game: true, body: `
<p>When only your ships are left at a star after the battle, your warships attack enemy colonies there (unless your standing orders say not to).
An undefended colony falls at once; otherwise your ships fight its missile bases. A colony with a planet shield cannot be attacked, unless the game has optional rule D (weaker planet shields).</p>
<p>You hold a conquered colony as long as a warship of yours stays at its star. If you lose it, the turn's report tells you. Tap the star: its panel lets you <b>ravage</b> it (kill its people; limited by your warships there)
or <b>destroy its factories</b>.</p>` },
	{ id: 'capital', section: 'Fighting', title: 'Capture the Flag: your capital', need: 'join', game: true, option: 'capture_the_flag', body: `
<p>Each empire has a capital. If it is conquered or lost, your empire falls; the last capital standing wins.</p>
<p>To move it, bring a fleet with a transport to the capital's star, select it and press <b>Load the capital onto this fleet</b>; then <b>Land the capital</b> at one of your colonies.
While it travels, only the carrying fleet takes new orders (unless you have Unlimited Ship Communication), and losing that fleet loses the game.</p>` },
	{ id: 'disasters', section: 'Fighting', title: 'Random disasters', need: 'join', game: true, option: 'disasters', body: `
<p>Meteors, asteroids, solar flares and plague can strike colonies. Missile bases and shields help against impacts; Medicine research fights plague.
Fleets can carry plague from star to star.</p>` },
	{ id: 'bioweapons', section: 'Fighting', title: 'Bioweapons', need: 'join', game: true, option: 'bioweapons', body: `
<p>In this game you can make plagues. Each works against <b>one species</b> only (a race, or Humans), wherever its people live: also people of yours, if you are of that species.</p>
<ul><li><b>Research:</b> first Medicine's <i>sanitation</i>, then <i>xenobiology</i>. It opens a <b>project</b> for every species you have met (10 EDP a try). Tailored pathogens and resistant strains make plagues deadlier;
against resistant strains the victim's Medicine counts one level less.</li>
<li><b>Projects</b> work by chance: better with more research, the longer you have known them, and once you know a world of theirs. After three failures the fourth works. The Research panel shows your chances and the plagues you hold; you can keep them as long as you like.</li>
<li><b>Release:</b> open the star, choose <b>Release a plague</b> at the planet, and have any ship there after the turn's fighting. A lone scout will do. Each plague works once. Medicine may stop it, and you are only told how it went if you have ships there.</li>
<li><b>Delayed onset</b> (needs only xenobiology) lets you choose at the project when that plague breaks out: about 2, 4, 6 or 8 turns after its release. The real time is up to a quarter shorter or longer, and nobody is told. Your scout can be far away by then.</li></ul>
<p><b>Star charts:</b> when scouts or colony ships of others may land at a colony, both sides learn something. The colony's owner learns every star those ships have been to; the visitor learns every star the ship that founded the colony had been to.
You then know the planets there as if you had explored them. Ships that travel together share what they know. Warships do not trade, and nobody trades while a warship of the visitor is at the star.</p>
<p><b>To protect yourself</b>, see <b>More → Standing orders</b>: forbid scouts of others to land at your colonies (then nobody can release a plague there, unless they have a warship at the star; but you trade no star charts either), let missile bases shoot at them, or order
<b>quarantine</b>, which keeps your fleets from carrying a plague on. Medicine makes plagues less likely and shorter.</p>
<p>A plague that was made looks like any other. With random disasters in the game you cannot be sure which it was.</p>` },

	{ id: 'life-support', section: 'Production and research', title: 'Enhanced life support', need: 'join', game: true, option: 'I_life_support', body: `
<p>In this game research makes transports bigger. A transport costs 1 EDP at any size.</p>
<ul><li><b>Life support 2, 3 and 4</b> (15, 30 and 60 EDP) let new transports carry 2, 4 and then 8 million people instead of 1. Those built before keep their size.</li>
<li>Ships are filled one after the other; the last may be part full. Your fleet list shows how many people are aboard, and <b>Colonize</b> how many are in each transport.</li>
<li><b>Landing:</b> you choose how many people land, not how many ships. The emptiest transports go first; a transport is used up when it is empty.</li>
<li><b>Splitting a fleet:</b> the fullest transports go to the new fleet first.</li>
<li><b>Mind the risk:</b> when a transport is lost, everybody aboard is lost with it. Explore first, or send a warship along.</li></ul>` },
	{ id: 'agriculture', section: 'Production and research', title: 'Agriculture', need: 'join', game: true, option: 'J_agriculture', body: `
<p>Four technologies, one for each type of planet: terran (25 EDP), sub-terran (35), minimal-terran (45) and barren (55, needs Controlled Environment). For all your planets of that type:</p>
<ul><li><b>More room:</b> they hold 20 million more people.</li>
<li><b>Food:</b> the room nobody lives in yet is farmed. It brings 1 EDP for every 2 million people that could still live there, each time the colony produces, but never more than 1 EDP for every 2 million who do live there. So a half full planet grows the most food.</li></ul>
<p>The Production dialog shows how much of a colony's EDP comes from food.</p>` },
	{ id: 'terraforming', section: 'Production and research', title: 'Terraforming', need: 'join', game: true, option: 'K_terraforming', body: `
<p>Make a planet better: sub-terran into terran (research 25 EDP), minimal-terran into sub-terran (35), barren into sub-terran (45, needs Controlled Environment).</p>
<ul><li>A colony pays for its own planet, in the <b>Production</b> dialog: at least 5 EDP to begin, and more whenever it produces again.</li>
<li><b>The more you put in, the faster it goes:</b> 5 EDP take 12 turns, 10 take 6 and 15 take 4. Barren planets take half as long again.</li>
<li>The work stands still while somebody else holds the colony, and is lost if the colony is.</li>
<li>The new type counts at once: for growth, for who can settle there, and for points.</li>
<li><b>Controlled Environment</b> is something else: domed cities, so that people can live on a barren planet as it is.</li>
<li>With expanded technology there is climate control too. A planet cannot have both at the same time.</li></ul>` },
	{ id: 'overcrowding', section: 'Production and research', title: 'Overcrowding', need: 'join', game: true, option: 'M_overcrowding', body: `
<p>In this game people over a planet's limit do not die. But they earn nothing, and the colony loses 1 EDP for every 2 million of them.</p>
<p>So a colony with room for 60 million and 80 million people earns 50 EDP from them: 60, less 10. People go on growing in number, so a colony that is left alone earns less and less. The Production dialog shows the loss. Overcrowded planets pay 2 EDP more for food, if the game has Trade. Emigrants, more room (Agriculture, if the game has it) or new colonies help.</p>
<p><b>Collapse:</b> a colony where twice as many people live as it has room for, or more, collapses when it produces. Those who emigrate in that turn are safe. A colony held by an enemy collapses too, and nobody can emigrate from there. The people left are:</p>
<table><tr><th>Planet</th><th>Left</th></tr><tr><td>Terran</td><td>3 million</td></tr><tr><td>Sub-terran</td><td>2 million</td></tr><tr><td>Minimal-terran</td><td>1 million</td></tr><tr><td>Barren</td><td>nobody: the colony is gone</td></tr></table>
<p>The Production dialog warns you.</p>
<p>For the "500 million" victory, only people who have room count.</p>` },
	{ id: 'ship-speeds', section: 'Fighting', title: 'Ship speeds and scattering', need: 'join', game: true, option: 'N_ship_speeds', body: `
<p>In this game not all ships are equally fast. The speed shown at the top is that of your warships.</p>
<ul><li><b>Scouts</b> go 1 unit a turn further.</li>
<li><b>Transports</b> go 1 unit less, but at least 1.</li>
<li>A fleet goes at the speed of its slowest ship. So let scouts go alone, and send transports early.</li></ul>
<p><b>Scatter:</b> a standing order for transports (and traders), for all your fleets or one. Where there are more enemy warships than yours, they do not wait to be shot at: they flee in different directions, to different colonies of yours. Each enemy warship that yours do not keep busy has one shot at catching one. They then land nobody there, and you have to gather them again.</p>` },
	{ id: 'wormholes', section: 'Playing', title: 'Wormholes and ruins', need: 'join', game: true, option: 'O_wormholes', body: `
<p>Wormholes join places that are far apart. They are there from the start, but you have to find them. Some ends are at a star, others in empty space.</p>
<ul><li><b>Survey ships</b> (8 EDP, no research needed) find an end from 1 unit away, or 3 once you have Wormhole theory. Other ships and colonies notice an end only exactly where they are.</li>
<li><b>Who goes first:</b> while you do not know where a wormhole leads (a <b>?</b> on the map), only survey ships can go through. After that all your ships can, except traders.</li>
<li><b>To go through:</b> select the fleet. If it is at the wormhole or gate, choose in <b>Wormholes and gates</b> on its card and press <b>Go through</b>. If it is elsewhere, tap the star or the end on the map and press <b>Send … through</b> there. The fleet flies there and is through in the same turn. If enemy warships are at that star when it arrives, it has to fight first.</li>
<li><b>Out in empty space</b> a fleet can get its next order at once.</li>
<li><b>Command range</b> goes through a wormhole whose two ends you know.</li>
<li><b>Mass closes it.</b> The more goes through in one turn, the longer it stays closed. Scouts and transports count 1, survey ships and corvettes 2, cruisers and habitat ships 4, dreadnoughts and carriers 8 (patrol boats aboard 1 each). Below 10 in all it stays open; 12 close it for 1 turn, 20 for 4 and 40 for 16. A fleet that comes meanwhile waits.</li>
<li><b>Not all are stable.</b> Of some, one end wanders off after some turns, and has to be surveyed again. Only <b>Wormhole dynamics</b> (40 EDP, after Wormhole theory) tells you which ones.</li>
<li>The more stars a map has, the more wormholes there are.</li></ul>
<p><b>Ruins:</b> some stars have ruins of vanished builders; you see them when you explore. Some hold a gate that still works for those who have Wormhole theory. Some hold an archive that helps the research of whoever settles there first. Others are only rubble.</p>` },
	{ id: 'gates', section: 'Playing', title: 'Jump gates', need: 'join', game: true, option: 'P_jump_gates', body: `
<ul><li><b>Wormhole theory</b> (30 EDP): your survey ships see further, and old gates in ruins work for you at stars you have explored.</li>
<li><b>Jump gates</b> (60 EDP): a colony can build a gate, in two parts of 20 EDP each.</li>
<li><b>Mass transit</b> (80 EDP): your ships count half when they go through a gate or a wormhole.</li></ul>
<p>From any gate you can use, a fleet reaches any other in one turn: select it and use <b>Wormholes and gates</b> on its card if it is at the gate, or open the star of the gate. What goes through closes both gates as it does a wormhole. Whoever conquers the colony has its gate.</p>` },
	{ id: 'interdiction', section: 'Fighting', title: 'Gravity wells', need: 'join', game: true, option: 'Q_interdiction', body: `
<ul><li><b>Gravity wells</b> (45 EDP): a colony can build one for 15 EDP. Enemy fleets that come within 1.5 units are stopped there for the rest of the turn, and go on in the next. You are told who it was.</li>
<li><b>Interdictors</b> (90 EDP): your cruisers and dreadnoughts do the same around a star where they rest.</li>
<li>Fleets of only scouts, survey ships and traders slip past.</li>
<li>Enemies cannot use a gate inside a well. Wormholes are not affected.</li></ul>` },
	{ id: 'cloaking', section: 'Fighting', title: 'Cloaking and sensors', need: 'join', game: true, option: 'R_cloaking', body: `
<p><b>Stealth</b></p>
<ul><li><b>Low emissions</b> (40 EDP): enemies who see your fleets learn only that there are some ships, and whether they are warships. In a battle everybody sees everything.</li>
<li><b>Cloaking device</b> (100 EDP): fleets of nothing but scouts, survey ships and corvettes can be cloaked. Switch it on in <b>Standing orders</b>, for all your fleets or for one.</li></ul>
<p><b>What a cloaked fleet does:</b> nobody sees it, stops it or is told of it, and it passes enemy fleets. But it does not fight, besiege or hold a colony, and it does not count for points. Switch cloaking off to do that: the fleet then shows itself at the start of the turn.</p>
<p><b>Sensors</b></p>
<ul><li><b>Deep scan</b> (30 EDP): your colonies see enemy fleets up to 4 units away, also between the stars, and exactly what they are.</li>
<li><b>Tachyon net</b> (80 EDP): within 2 units of your colonies enemy fleets cannot stay cloaked.</li></ul>
<p>A gravity well stops cloaked warships too, and its owner is told.</p>` },
	{ id: 'buoys', section: 'Other players', title: 'Sensor buoys', need: 'join', game: true, option: 'V_sensor_buoys', body: `
<p>A sensor buoy stays in space where you leave it, and tells you who passes. Only you know where your buoys are and what they see.</p>
<p><b>Buying and loading</b></p>
<ol><li>Research <b>Sensor buoys</b> (15 EDP).</li>
<li>Buy them in the production window under <b>Buy hardware</b>: type how many EDP to spend, and it shows how many buoys you get. A colony keeps them in its warehouse until your ships take them. Whoever holds the colony has them.</li>
<li>At the end of a turn, ships at your colonies fill up by themselves. To choose what a fleet takes, untick <b>Fill up at my colonies</b> in its orders.</li></ol>
<table><thead><tr><th>Ship</th><th>Places for buoys</th></tr></thead><tbody>
<tr><td>Survey ship</td><td>15</td></tr><tr><td>Scout</td><td>10</td></tr><tr><td>Dreadnought</td><td>8</td></tr><tr><td>Cruiser</td><td>5</td></tr><tr><td>Corvette</td><td>2</td></tr></tbody></table>
<p><b>Leaving them</b></p>
<ul><li><b>A line:</b> select the fleet and press <b>Lay a line</b>. Click where the line starts, then where it ends: stars or any point. The fleet flies to the start and leaves buoys all the way to the end, over as many turns as it takes. You choose how far apart they are.</li>
<li><b>One spot:</b> press <b>Leave some at one spot</b>. The slider says where on this turn's way.</li></ul>
<p>A line that ends in empty space goes on to the nearest star you have explored. With Unlimited Ship Communication the fleet waits at the end instead.</p>
<p><b>What they see</b></p>
<p>On the map a buoy is a small diamond, and the light circle around it is what it can see. <b>History</b> tells which ships flew through your circles, and from where to where. A fleet that stops inside one stays on your map.</p>
<ul><li>You are told whose ships they are only if your own ships or colonies have seen that player with such a ship before.</li>
<li>Each cloaked ship that passes has a small chance to be noticed. When one is, you learn how many were noticed, not what they are.</li>
<li>Enemy warships that pass within 0.3 units of a buoy destroy it, unless they are cloaked. You are told that it has gone silent.</li></ul>
<p><b>Better buoys</b></p>
<p>The first kind sees 1 unit far and works for 8 turns. Research brings buoys that see 2 and then 3 units far (25 and 40 EDP), and that work for 16 and then 32 turns (20 and 30 EDP). Each of these steps makes a buoy one size bigger. 1 EDP buys 10 sizes, and a bigger buoy takes more places on a ship. You can go on buying the simpler ones. Buoys already in space stay as they are.</p>` },
	{ id: 'resistance', section: 'Other players', title: 'Reports from occupied colonies', need: 'join', game: true, option: 'W_resistance', body: `
<p>When somebody conquers your colony, its people go on telling you what they see. You no longer see the star yourself, unless you have a ship or a free colony there.</p>
<ul><li><b>Ships at the star.</b> The map and the star's panel show what your people reported this turn.</li>
<li><b>What is built and researched there.</b> <b>History</b> tells you when that colony produces. A quarter of the research you hear about counts for you too, if you could research it yourself. The player who paid for it loses nothing.</li></ul>
<p><b>Reports can be missing, and they can be wrong.</b> Nothing marks a wrong one. Four of five are right if nobody hinders them. Fewer are when</p>
<ul><li>warships of the player who holds the colony are at the star,</li>
<li>that player pays for <b>Counter-intelligence</b> there, or</li>
<li>fewer of your people are left than when it was conquered.</li></ul>
<p><b>If you hold somebody else's colony</b>, you can pay for counter-intelligence in the production window, under <b>People and projects</b>. It lasts until that colony produces again.</p>
<p>The reports end when the colony is free again, or belongs to the other player for good.</p>` },
	{ id: 'foresight', section: 'Other players', title: 'Foresight and deception', need: 'join', game: true, option: 'T_foresight', body: `
<p><b>With this rule, what you see of others may be old, and it may be false.</b></p>
<p>You see who lives at a star only while you have a ship or a colony there. After that the map keeps what you saw last: such colonies are drawn faintly, and the star's panel names the turn. Scouts that trade star charts trade newer reports too, if bioweapons are in the game.</p>
<p><b>Foresight</b></p>
<ul><li><b>Statistics</b> (25 EDP): <b>More → Score</b> adds up what you know of each other player. It counts only colonies you have seen or been told about, as they were then.</li>
<li><b>Forecasting</b> (45 EDP): you see enemy fleets on their way to your colonies, wherever they are, and where the fleets you see are going and came from. On the map, dashes lead to where a fleet is going and dots to where it came from. <b>More → Players</b> shows what the players you have met have researched and what they are paying for.</li>
<li><b>Census</b> (60 EDP): where you have a ship or a colony, you see the people, factories and missile bases of others. Statistics then count people too.</li>
<li><b>Assimilation</b> (110 EDP): win over the people of a colony you have conquered. Open its star and tick <b>Win over its people</b>. For 12 turns you get no EDP from it, and you must keep holding it. An enemy warship that you can see at the star starts the 12 turns again. The old owner is told. Then the colony is yours like any other, and needs no warship.</li></ul>
<p><b>Deception</b></p>
<ul><li><b>False signals</b> (30 EDP): your fleets can look twice or half as big to others. Choose it in <b>Standing orders</b>, for all your fleets or for one.</li>
<li><b>False course</b> (50 EDP): forecasts cannot tell where your fleets are going or came from. In a fleet's own standing orders you can name the stars that they show instead.</li>
<li><b>Masks</b> (70 EDP): a colony can look different to others. Choose its mask in the production window. It costs 3 EDP at each production, and falls when the colony cannot pay.</li></ul>
<table><thead><tr><th>Mask</th><th>What others see</th></tr></thead><tbody>
<tr><td>Weak</td><td>No shield, no missile bases, a third of the people</td></tr>
<tr><td>Strong</td><td>A shield, at least 20 missile bases, twice the people</td></tr>
<tr><td>Uninhabited</td><td>An empty planet. Nobody fooled by it attacks, visits or trades there. A capital cannot look uninhabited</td></tr></tbody></table>
<ul><li>Whoever attacks a masked colony, or tries to settle a planet that only looks empty, sees it as it is for 4 turns. The settlers stay aboard.</li>
<li>Your ships at the star, and a gravity well, can still be noticed.</li></ul>
<p><b>Illusions</b> (100 EDP): fleets and colonies that do not exist. A colony makes them in the production window, for 10 EDP each. You can have one for every three colonies you own.</p>
<ul><li><b>A fleet</b> of up to 10 ships of a kind you could build. It starts at the colony that makes it, and you send it around like a real one. Enemies stop for it. It ends when it meets enemies who believe in it. Warships that are not there also end when they have stood for a turn at a star where such enemies live.</li>
<li><b>A colony</b> on an empty planet that you know, within 4 units of a colony of yours. It can look weak (a quarter of the people it has room for) or strong (full, with a shield and 20 missile bases). It ends when somebody attacks it. Anybody can settle there.</li>
<li>Illusions never fight, explore, land, hold anything or count for points, and you see nothing through them. When one ends, everybody it fooled there is told that it was one, and whose.</li></ul>
<p><b>Who is fooled?</b> Forecasting sees through false signals, Census sees through a false course too, and Assimilation sees through everything. Everybody else sees the false picture, and nothing says that it is false. A battle shows the fleets as they are to everybody in it, until the end of the next turn.</p>` },
	{ id: 'harvesting', section: 'Production and research', title: 'Star harvesting', need: 'join', game: true, option: 'S_harvesting', body: `
<p>With <b>Solar collectors</b> (60 EDP) your colonies can build swarms of collectors around their stars. A star has room for three parts, whoever builds them. A part costs 30 EDP.</p>
<table><thead><tr><th>Star</th><th>Blue</th><th>Green</th><th>Yellow</th><th>Orange</th><th>Red</th></tr></thead><tbody>
<tr><td>EDP for each part, at every production</td><td>12</td><td>10</td><td>7</td><td>5</td><td>3</td></tr></tbody></table>
<ul><li><b>To build:</b> put EDP into <b>Swarm</b> in the production window, as much as you like each time. Each full 30 is a part. If somebody else takes the last place first, you get back what you put in.</li>
<li><b>A complete swarm dims its star,</b> and everybody sees that on the map. Fewer parts are seen only by those who have a ship or a colony there.</li>
<li><b>An attack</b> on the colony breaks one part each turn, and so does a solar flare. A planet shield prevents both.</li>
<li><b>Whoever conquers the colony</b> gets what the swarm earns, or can cut it down.</li></ul>
<p>With <b>Orbital habitats</b> (100 EDP) your colonies can build <b>habitat ships</b> (40 EDP). They fly like transports.</p>
<ul><li><b>To unfold one,</b> select its fleet and tick <b>Unfold</b>. At the end of the turn it becomes a place for 20 million people, at any star you have explored, also one without planets. Each star has room for one, and no enemy warship may be there.</li>
<li><b>People can land on it</b> in the same turn or later. They earn EDP and build as on a planet, but they do not grow in number, and a habitat gives no points.</li>
<li><b>Others learn of it</b> when they have a ship or a colony there. It can be attacked and conquered like a planet.</li></ul>` },
	{ id: 'trade', section: 'Production and research', title: 'Trade', need: 'join', game: true, option: 'L_trade', body: `
<p>Colonies can build <b>traders</b>: small (6 EDP, room for 3), medium (10 EDP, room for 6) and large (18 EDP, room for 12). Select the new fleet, choose two stars and press <b>Start trading</b>. It then goes to and fro by itself.</p>
<table><thead><tr><th>Cargo</th><th>Comes from</th><th>Sells for</th></tr></thead><tbody>
<tr><td>Food</td><td>terran planets</td><td>1 EDP on sub-terran planets, 2 on minimal-terran and barren ones</td></tr>
<tr><td>Metals</td><td>mineral-rich planets</td><td>2 EDP where there are factories, 1 elsewhere</td></tr>
<tr><td>Goods</td><td>planets with factories</td><td>2 EDP where there are none</td></tr></tbody></table>
<ul><li><b>Overcrowded planets are hungry:</b> where more people live than have room, food brings 2 EDP more than usual, on terran planets too. They have no food to sell until everybody has room again.</li>
<li>Anything from 6 units away or more brings 1 EDP more.</li>
<li><b>Markets are not endless.</b> What a planet has to sell and how much it buys depends on its people and factories. Open its star to see. Every 4 turns there is new stock.</li>
<li><b>Exotic:</b> you can trade with players you have met. A colony of another race pays from 2 EDP less to 3 more than usual. Each colony has its own taste, it changes every 4 turns, and you only learn it when you arrive.</li>
<li>The money is added to what a colony of yours has at its next production. A trader that earned it abroad brings it home first. The owner of a foreign market earns 1 EDP for every 2 units you sell there.</li>
<li><b>Visitors at your markets:</b> History tells you what the traders of others sold and bought at your colonies, and what you earned. While they are there, the star card and the list of enemy ships show what they have aboard. Others see the same of your traders at their colonies.</li>
<li><b>Who may trade with you:</b> everybody you have met, until you say no. Untick <b>May trade at my colonies</b> next to a player under <b>More → Players</b>. It counts from the next turn, and the other player is told. Their traders on the way to you turn back by themselves. Any that come or stay all the same sell and buy nothing, and your warships there treat them as enemies. Tick it again to let them in.</li>
<li><b>Known stars only:</b> traders go only to stars you have explored, or that another player has told you about. They do not explore.</li>
<li>Traders have no weapons, and are 1 unit a turn slower than your other ships. A fleet with a trader in it goes at the trader's speed. Command range does not matter to them.</li></ul>
<p><b>Danger.</b> The colony they visit leaves traders alone, if its owner lets them trade there. Other warships do not:</p>
<ul><li>Traders always try to flee, before the shooting starts. Your own warships there each keep one enemy warship busy. Every other one may go after one trader, and the faster it is, the more likely it catches it.</li>
<li><b>Scatter:</b> a standing order, for all your fleets or one. Where there are more enemy warships than yours, your traders and transports then flee in different directions, each part of a fleet to another colony of yours. A warship that misses one gets no second try. But you have to gather them again.</li>
<li><b>Your standing orders</b> say what your warships do with a trader they catch: fire at it, or make it <b>heave to</b>.</li>
<li>One warship then escorts each captured trader to your nearest colony. There the ship, its cargo and its money are yours.</li>
<li>An escort takes no orders and no part in battles until it is home. If enemy warships catch it, they can take the trader back.</li></ul>` },

	// ---- Other players ----
	{ id: 'players', section: 'Other players', title: 'Meeting other empires', need: 'join', game: true, body: `
<p>Empires you have not met show as gray <i>Unknown</i>. You meet one when your ships or colonies share a star, or you fight or see their ships; then their real name and color show.</p>
<p><b>More → Players</b> lists the empires you have met, with the turn and star where you first met each (tap the star to show it on the map). The History panel also has a <i>First contact</i> line for that turn.</p>
<p>There you can also give any empire you have met a private name and color that only you see.</p>` },
	{ id: 'advantages', section: 'Other players', title: 'Racial advantages', need: 'join', game: true, option: 'G_racial_advantages', body: `
<p>In this game each race has one advantage (Humans have none). Yours is in <b>More → Players</b>; another race's shows once you have met them.</p>` },
	{ id: 'chat', section: 'Other players', title: 'Chat', need: 'join', game: true, body: `
<p>The <b>Chat</b> panel is the game's message board. Pick <i>everyone</i> or one player (private) and type. The tab shows how many messages are new.
<b>mute</b> next to a message hides that player's messages for you only.</p>` },

	// ---- Creating games ----
	{ id: 'create', section: 'Creating games', title: 'Create a game', need: 'creator', body: `
<p>Press <b>Create a game</b> on the Games page. The main choices:</p>
<ul><li><b>Description:</b> up to 2048 characters for the players: how you want to play, your own rules, when you are online. Buttons do the formatting (headings, bold, lists inside lists, tables), <b>Preview</b> shows the result, and <b>Formatting help</b> has the signs to type.
You can change it on the game's <b>Details</b> page until the game starts; players who have joined get an announcement. Links and pictures are not possible.</li>
<li><b>Map:</b> The Frontier (the standard map), a map from the Maps page (yours or a public one), or <i>a new random map, just for this game</i> with the number of stars you give.
A private map can only be used in a game for invited users (players are AI or invited).</li>
<li><b>Players and seats:</b> 2 up to the map's number of entry points (4 on The Frontier, up to 12 on others); each seat is open, kept for an invited user, or an AI (with a level and race). Tick <i>I play in this game</i> to take the first open seat.</li>
<li><b>Invite players:</b> press 🔍, search by at least 3 letters of a user name or display name, and pick the players: up to 30, also more than there are open seats: the first to take them get in. Each gets an announcement. Until the game starts you can change who is invited on its <b>Details</b> page. To hold a seat for one certain user, set that seat to <i>invite a user</i> instead (🔍 finds them too).</li>
<li><b>Races and entry points:</b> chosen by each player, fixed, or random. Tick <i>players may share a race</i> to let several players have the same race; each copy plays by that race's rules with its own title and color. Without it, seats past the four races play as Humans.</li>
<li><b>Who can join:</b> anyone, or invited users only (and those you give the invitation link).</li>
<li><b>Start the game:</b> when you press <b>Start</b> (on the game's Details page), or by itself as soon as every seat is taken.</li>
<li><b>Turn time limit:</b> how long players have for each turn: 1 to 30 days, or 1 to 15 minutes for a <i>real-time</i> game where everyone plays at once; <i>none</i> for test games.</li>
<li><b>A player who misses the time limit:</b> leaves the game (see <i>A player who leaves</i>), or is skipped (their turn is played as if they had ended it without orders).</li>
<li><b>Game length</b> (44 turns or more, or no limit) and <b>ways to win</b>. How many terran planets it takes depends on the map: on the number of its stars and their colors. With two or more people, the <b>last human standing</b> always wins: who is left when all others who are people are out or have left. A game with no turn limit needs one of the other ways to win, or optional rule D (weaker planet shields): without rule D a colony with a planet shield cannot be conquered, so last human standing and Capture the Flag might never decide the game. A solo game with rule D needs a way to win or Capture the Flag.</li>
<li><b>Scenario:</b> standard (fleets enter from the edge, optional 25 EDP opening purchase) or quick start (a colonized home star, more ships, Industrial Technology and Speed 3 from the beginning; no opening purchase).</li>
<li>Options: expanded technology, Capture the Flag, random disasters, bioweapons, and the optional rules (hover one for a summary). The guarded-star rule (H2) needs a map with a guarded star.</li>
<li><b>Changing the optional rules later:</b> press <b>Change the optional rules</b> on the game's <b>Details</b> page. You can do that until another player joins or the game starts. Players you invited who have not joined yet see the new rules when they open the game.</li>
<li><b>A player who leaves</b>: taken over by an AI, frozen, or removed; and how many times you may let someone back in.</li>
<li><b>Look:</b> <i>Account look</i> (each player's own), or one you pick, which every player then sees in this game.</li></ul>
<p><b>Quick solo game</b> (next to <b>Create a game</b> on the Games page) makes and starts a game for you alone against 1 to 7 AIs in one press:
AIs of random levels, races assigned at random, a map made for the game, standard rules and no turn time limit. It is named with the date and time you made it, and is invitation only, so nobody else can join.</p>` },
	{ id: 'again', section: 'Creating games', title: 'Copies and templates', need: 'creator', body: `
<p>Two ways to create a game without setting everything again:</p>
<ul><li><b>Create a game like this one</b>, at the bottom of a game's <b>Details</b> page, opens the create page with the settings of that game filled in. If you created it, the players are too: those you invited and those who joined. Change what you like, then press <b>Create</b>.</li>
<li><b>Templates:</b> at the bottom of the create page, give the settings a name and press <b>Save the template</b>; you need not create the game. Next time, pick it under <b>From a template</b> on the Games page, or at the top of the create page. A template holds the seats, rules, time limit and description, but not who is invited. You can keep 30; only you see them.</li>
<li>A game on a random map is copied with the number of stars: the new game gets a new map.</li></ul>
<p><b>Manage templates</b> (on the Games page beside the list, and at the top of the create page) opens <b>Your templates</b>. It lists them all, each with its map, players, length, time limit and rules; open <b>All settings</b> to see everything. For each one:</p>
<ul><li><b>Create a game:</b> opens the create page with its settings filled in.</li>
<li><b>Edit:</b> opens the same settings to change. <b>Save changes</b> keeps them, <b>Cancel</b> leaves the template as it was. No game is created.</li>
<li><b>Rename:</b> gives it another name.</li>
<li><b>Duplicate:</b> makes a copy to change on its own.</li>
<li><b>Delete:</b> removes it.</li></ul>
<p>Games made from a template stay as they are when you change or delete it.</p>` },
	{ id: 'length', section: 'Creating games', title: 'Which rules suit a long game?', need: 'creator', body: `
<p>A game has 44 turns or more: you set how many. Some rules only show what they can do in a long game, or one with <b>no turn limit</b>:</p>
<table><thead><tr><th>Rule</th><th>Best length</th><th>Why</th></tr></thead><tbody>
<tr><td>Ways to win: terran planets, 500 million people, guarded star, secret target, Capture the Flag</td><td>any</td><td>May be better suited to longer games.</td></tr>
<tr><td>Expanded technology</td><td>44 turns or no limit</td><td>There is more to research. Mega missile bases, monitors and climate control come after turn 44.</td></tr>
<tr><td>Bioweapons</td><td>36 turns or more</td><td>First you must meet others and do the research; the first plagues come out around turn 30. Resistant strains need still longer.</td></tr>
<tr><td>Random disasters</td><td>any</td><td>They strike from the start, but the higher levels of Medicine need a long game.</td></tr>
<tr><td>E. Ship range 16</td><td>no turn limit</td><td>It changes Unlimited Ship Range, which is hardly researched before turn 44.</td></tr>
<tr><td>I. Enhanced life support</td><td>44 turns or no limit</td><td>There are three levels to research, one after the other.</td></tr>
<tr><td>J. Agriculture, K. Terraforming, L. Trade</td><td>60 turns or more</td><td>They pay off slowly: planets fill up, change and trade over many turns.</td></tr>
<tr><td>M. Overcrowding</td><td>any</td><td>From about turn 30 on, full planets need your care.</td></tr>
<tr><td>N. Ship speeds</td><td>44 turns or no limit</td><td>Colony ships need longer, above all before you have Speed 3.</td></tr>
<tr><td>O. Wormholes and ruins</td><td>any</td><td>They are there from the first turn.</td></tr>
<tr><td>P. Jump gates, Q. Interdiction, R. Cloaking and sensors, S. Star harvesting, T. Foresight and deception, U. Boats and carriers, V. Sensor buoys</td><td>60 turns or more</td><td>The research comes late: around turn 45 and after. In rule T, Masks, Assimilation and Illusions come around turn 65.</td></tr>
<tr><td>C. Robotic Industry limit, D. weaker planet shields</td><td>44 turns or no limit</td><td>These technologies come late: around turn 44 and after.</td></tr>
<tr><td>Colonies share research, simple growth, stronger cruisers, research limit, racial advantages</td><td>any</td><td>They matter from the first turns on.</td></tr></tbody></table>
<p>The turns were measured in games of computer players; people may be quicker.</p>` },
	{ id: 'manage', section: 'Creating games', title: 'Run your game', need: 'creator', body: `
<ul><li>On your game's <b>Details</b> page, press <b>Start the game</b> when you are ready; empty seats can go to AI players. Nobody can join after that.</li>
<li><b>Delete</b> removes a game that has not started. Games nobody starts are deleted after 30 days (not those Sun Barons made), and finished games 90 days after they end.</li>
<li><b>Players who left</b> lists who resigned or missed the time limit; <b>Let back in</b> returns their empire to them, if the game allows it.</li>
<li>In your game's chat you can <b>remove</b> a message for everyone.</li></ul>` },

	// ---- Star maps ----
	{ id: 'maps', section: 'Star maps', title: 'Star maps', need: 'join', body: `
<p>The <b>Maps</b> page (top) lists the maps everyone can use: The Frontier (the standard map), twelve maps of real stars, and maps made by players and approved by an admin.
<b>View</b> shows one: stars by type (B blue, F green, G yellow, K orange, M red), clouds, the numbered entry points (◇) where empires enter, the home stars (○) used by the quick start, and the guarded star (□).
<b>Download</b> saves it as a file.</p>
<p><b>Real stars.</b> Three maps in each of four sizes, from real star catalogues (HYG and ESA Gaia):
small, for 4 players (55 stars): Sol's Neighbourhood, the Hyades, the Pleiades;
medium, for 6 (100 stars): the Beehive, the Alpha Persei cluster, Orion's Belt and Sword;
large, for 8 (170 stars): Forty Light-Years, Antares and Rho Ophiuchi, Omega Centauri;
very large, for 10 (260 stars): the Orion Arm, 47 Tucanae, the Large Magellanic Cloud.
Nearby stars are seen from above the Milky Way; distant groups as they look in the sky. Stars keep their real names where they have one and their real types (O and A count as B);
spacing is scaled to match The Frontier. Home stars are real G stars where one is close enough, and clouds sit where real nebulae are, unless a map's description says they are made up.</p>
<p>A game keeps its own copy of its map, so a map that changes later never changes a game.</p>` },
	{ id: 'maps-make', section: 'Star maps', title: 'Make a map', need: 'creator', body: `
<ol><li>On the <b>Maps</b> page, under <i>New map</i>, give the number of stars and players and press <b>Generate</b>.
Stars are scattered as thickly as real stars near the Sun, seen from above, and spaced like The Frontier, so speeds and ranges feel the same.
Tick <i>let the generator pick…</i> to have it place the entry points (evenly along the edge), home stars, the guarded star and clouds too.
Or upload a map file instead (see <i>The map file</i>), or <b>Copy to my maps</b> to start from another map.</li>
<li>Change it with the tools above the map:
<ul><li><b>Look:</b> drag to move. To zoom, use the <b>+</b> and <b>−</b> buttons on the map or the scroll wheel of your mouse.</li>
<li><b>Paint cloud</b> (press and drag; the slider sets the brush) and <b>Erase cloud</b>. Clouds never cover a star or an entry point.</li>
<li><b>Entry points:</b> click near the edge to add one, click one to remove it. The map takes one player per entry point.</li>
<li><b>Home stars:</b> pick the entry, then click its star (it becomes type G).</li>
<li><b>Guarded star:</b> click a star; click again to clear.</li></ul>
<b>Let the generator pick</b> fills in any of these for you.</li>
<li>Press <b>Check</b>, then <b>Save</b>. A map must pass every check to be saved:
names of 3 to 20 letters or digits, all different; stars at least 1 unit apart; no star inside a cloud; entry points at the edge;
every star reachable from every entry point in hops of 8 units or less; one home star (type G) per entry point.
An <i>uneven start</i> (some entry points with far fewer stars nearby) is only a warning.</li></ol>
<p>The editor does not move, add or rename stars: change those in the file and upload it again. A map does not say which planets its stars have: every game rolls them.</p>` },
	{ id: 'maps-share', section: 'Star maps', title: 'Private and public maps', need: 'creator', body: `
<p>A new map is <b>private</b>: only you see it, and you can use it in your own games for invited users. <b>Offer to everyone</b> sends it to the admins;
once one approves it, everyone can use it. If it is not approved you get an announcement with the reason.</p>
<p>Saving a change to a public map makes it private again until it is approved anew. <b>Make private</b> takes it back; <b>Delete</b> removes it (games using it keep their copy).</p>` },
	{ id: 'map-format', section: 'Star maps', title: 'The map file', need: 'creator', body: `
<p>A map file is JSON. Distances are in map units (ships move 2 to 8 a turn); east and north are positive.</p>
<pre>{
 "name": "My map", "description": "…", "max_players": 4,
 "stars":   [{"name": "Vega", "x": 1.5, "y": -3, "type": "G"}, …],
 "clouds":  [{"x": 0, "y": 2, "r": 1.2}, …],
 "entries": [{"x": -14, "y": 10}, …],
 "home_stars": ["Vega", …],
 "guarded": "Rigel"
}</pre>
<ul><li><b>type</b>: B, F, G, K or M.</li>
<li><b>clouds</b>: discs; overlapping discs make one cloud.</li>
<li><b>entries</b>: one per player (<b>max_players</b> of them), numbered from 1 in this order.</li>
<li><b>home_stars</b>: one type G star per entry, in the same order (the quick-start scenario puts each empire's home colony there).</li>
<li><b>guarded</b>: optional; where the guarded-star rule puts 5 neutral dreadnoughts.</li></ul>` },

	// ---- Admin ----
	{ id: 'admin-users', section: 'Admin', title: 'Users and permissions', need: 'admin', mode: 'local', body: `
<p>The <b>Admin</b> page (top right) has a section for each job; they start folded, and a press on a section's title opens or folds it (remembered on this device). <b>Users</b> lists every user. Tick what each may do:</p>
<ul><li><b>join</b>: join games (every new account has it);</li>
<li><b>view</b>: see games in play they are not in;</li>
<li><b>creator</b>: create games;</li>
<li><b>admin</b>: this page.</li></ul>
<p><b>system password</b> makes a user sign in with this computer's account password. <b>Disabled</b> blocks sign-in and ends their sessions.
<b>Reset password</b> shows a new temporary password to pass on. You cannot remove your own admin role or disable yourself.</p>` },
	{ id: 'admin-users-aws', section: 'Admin', title: 'Users and permissions', need: 'admin', mode: 'aws', body: `
<p>The <b>Admin</b> page (top right) has a section for each job; they start folded, and a press on a section's title opens or folds it (remembered on this device). <b>Users</b> lists every user. Tick what each may do:</p>
<ul><li><b>join</b>: join games;</li>
<li><b>view</b>: see games in play they are not in;</li>
<li><b>creator</b>: create games (every new account has join and creator);</li>
<li><b>admin</b>: this page. Members of the Cognito group "admin" get every role at sign-in.</li></ul>
<p><b>Subscribed until</b>: a date gives that account a subscription through the end of that day (UTC); clear it to end it. A bought subscription is shown below it as "paid until", and counts by itself: the later date wins.
<b>Disabled</b> blocks sign-in. <b>Reset password</b> makes Cognito email them a code to choose a new one. You cannot remove your own admin role or disable yourself.</p>` },
	{ id: 'admin-games', section: 'Admin', title: 'Running games and games not started', need: 'admin', body: `
<p>The Admin page lists running games with their last turn. <b>End now</b> finishes a game; it is scored as it stands.
<b>Not started</b> lists the games that wait for players or for their creator; tap a name for its details, or <b>Delete</b> the game.
Admins can also remove messages in any game's chat.</p>` },
	{ id: 'themes', section: 'Themes', title: 'Looks and themes', need: 'join', body: `
<p>A game's look (its colors, font and pictures) is chosen by its creator: one of the four built-in sets (<a href="/art" target="_blank">samples</a>) or a <b>theme</b> a creator made.
If the creator picked none, you play in your <b>Account look</b>, which you choose on the <i>Account</i> page; it is also the look of all other pages. The <b>Themes</b> page (top) lists the themes everyone can use; <b>View</b> shows one with a preview.</p>
<p>A game keeps its own copy of its theme, so a theme that changes later never changes a game.</p>` },
	{ id: 'themes-make', section: 'Themes', title: 'Make a theme', need: 'creator', body: `
<ol><li>On the <b>Themes</b> page press <b>New theme</b> (or upload a theme file, or <b>Copy to my themes</b>).</li>
<li>Pick the built-in set to start from, a font from the list, and change any colors: panels and text, the five star types, the players.
Clouds, routes and range circles have their own colors. Anything you leave alone comes from the set (× puts a color back).</li>
<li>Upload SVG pictures for any of the fixed list: map background, star, colony, fleet and entry markers, eight ships, five race emblems, four planets.
The preview shows the result as the game will draw it. Then <b>Save</b>.</li></ol>
<p>A saved theme is <b>private</b>: you can use it at once in your own games by invitation (players are AI or invited).
<b>Offer to everyone</b> sends it to the admins; once approved it can be picked for any game. Changing an offered or public theme makes it private again.</p>` },
	{ id: 'theme-pictures', section: 'Themes', title: 'Theme pictures', need: 'creator', body: `
<p>Each picture is an SVG file with a <code>viewBox</code>. Use <code>currentColor</code> for the parts that should take the color of the thing drawn:
the star type for stars, the player for ships, emblems, colonies and fleets. The game scales pictures to fit: stars about 17 pixels across, ships and planets 28 (in the star card, the fleet lists and the purchase screens), emblems 16;
the background fills the whole map (cut to fit, not stretched).</p>
<p>Only drawing is kept: shapes, paths, text, gradients, patterns, masks, clip paths and simple filters.
Scripts, event handlers, style sheets and <code>style</code> attributes, links, images, outside files and fonts, <code>&lt;use&gt;</code> and <code>&lt;foreignObject&gt;</code> are removed, and the check lists what was removed.
Ids are renamed so pictures cannot clash. Limits: 24 kB per picture (6 kB for the star, colony, fleet and entry, which are drawn many times), 400 parts, 6 filters, 400 kB for all.</p>
<p>A theme file is JSON: <code>{ "name", "description", "base", "font", "light", "ui": {colors}, "starColors": {blue, green, yellow, orange, red}, "players": {beavers, bwbach, alp, badgers, human}, "cloud", "route", "range", "pictures": { "ship_scout": "&lt;svg …&gt;", … } }</code>.
<b>Download</b> saves one to start from.</p>` },
	{ id: 'admin-quick', section: 'Admin', title: 'Quick games for visitors', need: 'admin', body: `
<p><b>Admin → Quick games</b> makes public games so that visitors find games to join. Pick how many (1 to 10) and press <b>Make quick games</b>.
Each has 2 to 8 open seats at random, on a random map that seats them (a built-in map, an approved creator map, or one made on the spot),
the turn time limit you pick (3 days unless you change it; 1 to 15 minutes makes them real-time games), and a missed turn is skipped. They are made by "Sun Barons", who does not play. A quick game starts as soon as its last seat is taken, and only then;
in a real-time game, players who are not on the site at that moment lose their seats and it waits for others. It stays open until it fills or an admin deletes it.</p>
<p>Set <b>Kind</b> to <i>solo against AIs</i> for games with one open seat and the number of AIs you choose (1 to 11, at the level you choose, or random),
named "Solo game against N AIs". The map is picked to seat them all, and the game starts as soon as one player joins.</p>
<p><b>Games kept open</b> is a list of kinds of game: players, turn time, and how many of them should always be open to join. The server makes the missing ones when you save the list,
when a game starts or is deleted, and (on AWS) every morning. Players' own public games count too, if every seat is for a person.</p>` },
	{ id: 'admin-themes', section: 'Admin', title: 'Approving themes', need: 'admin', body: `
<p>Themes that creators offer to everyone wait under <b>Themes</b> on the Admin page. <b>samples</b> shows the theme;
<b>Approve</b> offers it in every game; <b>Not approved</b> asks for a reason, which the creator gets as an announcement. <b>Take back</b> withdraws an approved theme; games already using it keep their copy.</p>` },
	{ id: 'admin-maps', section: 'Admin', title: 'Approving star maps', need: 'admin', body: `
<p>Maps that creators offer to everyone wait under <b>Star maps</b> on the Admin page. <b>open</b> shows the map; <b>Approve</b> makes it public;
<b>Not approved</b> asks for a reason, which the creator gets as an announcement. <b>Take back</b> under <i>Public maps from creators</i> withdraws an approved map; games already using it are not touched.</p>` },
	{ id: 'admin-notices', section: 'Admin', title: 'Announcements, feedback and messages', need: 'admin', body: `
<p><b>Game descriptions:</b> on a game's <b>Details</b> page, <b>Remove the description</b> takes away what its creator wrote, also after the game has started. The creator gets an announcement. You cannot change the text.</p>
<p><b>Announcements</b> show at the top of every page, from a start time until an end time (or until deleted). Players can dismiss them.</p>
<p><b>Feedback</b> lists what players sent, newest first, with the game and turn or the page it was sent from; tick <i>done</i> when handled. New feedback is also emailed to all admins once a day, if the server is set up for it. <b>Reply…</b> answers whoever sent it; the feedback stays until you tick <i>done</i>. The list shows what is not done yet; you can also show done, replied or unreplied ones, and only those sent between two dates.</p>
<p><b>Message…</b> in the Users table writes to one user; tick <i>this is a warning about conduct</i> for a warning. They see it at the top of every page until they press <b>Got it</b>, from "the Sun Barons admins"; <b>Messages sent</b> shows who wrote it and whether it was read, and can show only replies, messages or warnings, only unread or read ones, or those sent between two dates.</p>` },

	// ---- Test server ----
	{ id: 'dev', section: 'Test server', title: 'Test users and Force turn', need: 'dev', game: true, body: `
<p>This is a test server. The menu at the top right acts as test users player1 to player3 without signing in.
In games you created, <b>Force turn</b> plays the turn at once without waiting for the others.</p>` }
];

/** Whether someone with these roles may see a topic. */
export function allowed(t: Topic, roles: string[] | null, dev: boolean, mode: Mode = 'local'): boolean {
	if (t.mode && t.mode !== mode) return false;
	if (t.need === 'anyone') return true;
	if (t.need === 'dev') return dev;
	if (!roles) return false;
	if (t.need === 'view') return roles.includes('view') || roles.includes('admin');
	return roles.includes(t.need);
}

/** The game options a topic depends on are on in this game (`options` from the game view). */
export function inGame(t: Topic, options: { expanded_tech?: boolean; disasters?: string; bioweapons?: boolean; capture_the_flag?: boolean; optional_rules?: string[] } | null | undefined): boolean {
	if (!t.game) return false;
	if (!t.option || !options) return true;
	if (t.option === 'bioweapons') return !!options.bioweapons;
	if (t.option === 'O_wormholes') return ['O_wormholes', 'P_jump_gates'].some((r) => options.optional_rules?.includes(r));     // (gates bring the wormholes)
	if (t.option === 'U_carriers') return !!options.expanded_tech || !!options.optional_rules?.includes('U_carriers');     // (the expanded research has the carriers)
	if (t.option === 'disasters') return !!options.disasters && options.disasters !== 'off';
	if (t.option === 'G_racial_advantages' || t.option === 'I_life_support' || t.option === 'J_agriculture' || t.option === 'K_terraforming' || t.option === 'L_trade' || t.option === 'M_overcrowding' || t.option === 'N_ship_speeds' || t.option === 'P_jump_gates' || t.option === 'Q_interdiction' || t.option === 'R_cloaking' || t.option === 'S_harvesting' || t.option === 'T_foresight' || t.option === 'V_sensor_buoys' || t.option === 'W_resistance') return (options.optional_rules || []).includes(t.option);
	return !!options[t.option];
}

/** Plain text of a topic, for searching. */
export const plain = (t: Topic) => (t.title + ' ' + t.body.replace(/<[^>]+>/g, ' ')).toLowerCase();

export function search(list: Topic[], q: string): Topic[] {
	const words = q.toLowerCase().split(/\s+/).filter(Boolean);
	return words.length ? list.filter((t) => words.every((w) => plain(t).includes(w))) : list;
}
