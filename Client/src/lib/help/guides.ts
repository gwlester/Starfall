// The public "How to play" pages: the help topics, grouped by subject, for people (and search engines) without an account.
// The texts themselves are those of the help (topics.ts), so there is one copy to keep up to date.
import { TOPICS, type Topic } from './topics.ts';

export interface Guide { slug: string; title: string; description: string; intro: string; topics: string[] }

export const GUIDES: Guide[] = [
	{ slug: 'first-steps', title: 'First steps', topics: ['about', 'tutorial', 'screen', 'turn'],
		description: 'What the game is, how the tutorial works, what is on the game screen, and how a turn is played.',
		intro: 'What the game is about, what you see on the screen, and how a turn goes.' },
	{ slug: 'explore-and-settle', title: 'Exploring and settling', topics: ['explore', 'move', 'colonize', 'fleets', 'colonies'],
		description: 'How to explore stars, move fleets, settle planets and look after your colonies.',
		intro: 'Finding out what is around the stars near you, and making a home there.' },
	{ slug: 'production-and-research', title: 'Production and research', topics: ['production', 'opening', 'research', 'expanded'],
		description: 'How colonies earn and spend: ships, factories, defenses, emigrants, and the technology paths.',
		intro: 'What your colonies earn, and what you can do with it.' },
	{ slug: 'battles', title: 'Battles and conquest', topics: ['combat', 'points', 'standing', 'conquer'],
		description: 'How space battles are fought, what offense, defense and damage mean, standing orders, and conquering colonies.',
		intro: 'What happens when fleets meet, and how a colony changes hands.' },
	{ slug: 'boats-and-carriers', title: 'Patrol boats, carriers and ship speeds', topics: ['boats', 'carriers', 'ship-speeds'],
		description: 'Patrol boats, gunboats and monitors that guard a system, the carriers that move them, and ship speeds.',
		intro: 'Ships that stay home, ships that carry them, and how fast each kind goes.' },
	{ slug: 'wormholes-and-gates', title: 'Wormholes, jump gates and gravity wells', topics: ['wormholes', 'gates', 'interdiction'],
		description: 'Optional rules for getting around: wormholes and ruins to survey, jump gates to build, and gravity wells that stop fleets.',
		intro: 'Optional rules that change how fleets get from star to star.' },
	{ slug: 'growing-an-empire', title: 'Growing an empire', topics: ['agriculture', 'terraforming', 'overcrowding', 'life-support', 'harvesting', 'trade'],
		description: 'Optional rules for an empire’s economy: agriculture, terraforming, overcrowding, life support, star harvesting and trade.',
		intro: 'Optional rules about people, planets and trade.' },
	{ slug: 'spying-and-deception', title: 'Spying and deception', topics: ['cloaking', 'buoys', 'foresight', 'resistance'],
		description: 'Optional rules about knowing and hiding: cloaking, sensor buoys, foresight, illusions, and reports from occupied colonies.',
		intro: 'Optional rules about what you know of others, and what they know of you.' },
	{ slug: 'winning', title: 'Score, winning and disasters', topics: ['score', 'capital', 'disasters', 'bioweapons'],
		description: 'How the score is counted, the ways to win, Capture the Flag, random disasters and bioweapons.',
		intro: 'What counts, how a game ends, and what can go wrong on the way.' },
	{ slug: 'other-players', title: 'Playing with others', topics: ['join', 'invite-link', 'players', 'advantages', 'chat'],
		description: 'How to join a game, invite friends, meet other empires, chat, and what sets the races apart.',
		intro: 'Finding a game, bringing friends, and meeting the other empires.' },
	{ slug: 'creating-games', title: 'Creating a game', topics: ['create', 'again', 'length', 'manage'],
		description: 'How to create a game: players and AI seats, maps, optional rules, turn time limits, copies and templates.',
		intro: 'Setting up a game the way you like it, for friends or against AI players.' },
	{ slug: 'maps-and-themes', title: 'Star maps and themes', topics: ['maps', 'maps-make', 'maps-share', 'themes', 'themes-make'],
		description: 'The star maps you can play on, real star clusters among them, and how to make your own maps and themes.',
		intro: 'Where a game takes place, and what it looks like.' }
];

const byId = new Map(TOPICS.map((t) => [t.id, t]));
export const guide = (slug: string): Guide | undefined => GUIDES.find((g) => g.slug === slug);
export const topicsOf = (g: Guide): Topic[] => g.topics.map((id) => byId.get(id)!);
