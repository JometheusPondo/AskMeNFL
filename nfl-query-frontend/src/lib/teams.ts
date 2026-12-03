import type { TeamEntity } from '@/api/contract';

export interface TeamInfo {
  abbr: string;
  name: string;
  color: string;
  color2: string;
}

// Static fallback for when a response has no team entity. Abbreviations follow nflverse, incl. relocated teams.
const TEAMS: TeamInfo[] = [
  { abbr: 'ARI', name: 'Arizona Cardinals', color: '#97233F', color2: '#FFB612' },
  { abbr: 'ATL', name: 'Atlanta Falcons', color: '#A71930', color2: '#000000' },
  { abbr: 'BAL', name: 'Baltimore Ravens', color: '#241773', color2: '#9E7C0C' },
  { abbr: 'BUF', name: 'Buffalo Bills', color: '#00338D', color2: '#C60C30' },
  { abbr: 'CAR', name: 'Carolina Panthers', color: '#0085CA', color2: '#101820' },
  { abbr: 'CHI', name: 'Chicago Bears', color: '#0B162A', color2: '#C83803' },
  { abbr: 'CIN', name: 'Cincinnati Bengals', color: '#FB4F14', color2: '#000000' },
  { abbr: 'CLE', name: 'Cleveland Browns', color: '#311D00', color2: '#FF3C00' },
  { abbr: 'DAL', name: 'Dallas Cowboys', color: '#003594', color2: '#869397' },
  { abbr: 'DEN', name: 'Denver Broncos', color: '#FB4F14', color2: '#002244' },
  { abbr: 'DET', name: 'Detroit Lions', color: '#0076B6', color2: '#B0B7BC' },
  { abbr: 'GB', name: 'Green Bay Packers', color: '#203731', color2: '#FFB612' },
  { abbr: 'HOU', name: 'Houston Texans', color: '#03202F', color2: '#A71930' },
  { abbr: 'IND', name: 'Indianapolis Colts', color: '#002C5F', color2: '#A2AAAD' },
  { abbr: 'JAX', name: 'Jacksonville Jaguars', color: '#006778', color2: '#D7A22A' },
  { abbr: 'KC', name: 'Kansas City Chiefs', color: '#E31837', color2: '#FFB81C' },
  { abbr: 'LA', name: 'Los Angeles Rams', color: '#003594', color2: '#FFA300' },
  { abbr: 'LAC', name: 'Los Angeles Chargers', color: '#0080C6', color2: '#FFC20E' },
  { abbr: 'LV', name: 'Las Vegas Raiders', color: '#000000', color2: '#A5ACAF' },
  { abbr: 'MIA', name: 'Miami Dolphins', color: '#008E97', color2: '#FC4C02' },
  { abbr: 'MIN', name: 'Minnesota Vikings', color: '#4F2683', color2: '#FFC62F' },
  { abbr: 'NE', name: 'New England Patriots', color: '#002244', color2: '#C60C30' },
  { abbr: 'NO', name: 'New Orleans Saints', color: '#D3BC8D', color2: '#101820' },
  { abbr: 'NYG', name: 'New York Giants', color: '#0B2265', color2: '#A71930' },
  { abbr: 'NYJ', name: 'New York Jets', color: '#125740', color2: '#000000' },
  { abbr: 'PHI', name: 'Philadelphia Eagles', color: '#004C54', color2: '#A5ACAF' },
  { abbr: 'PIT', name: 'Pittsburgh Steelers', color: '#101820', color2: '#FFB612' },
  { abbr: 'SEA', name: 'Seattle Seahawks', color: '#002244', color2: '#69BE28' },
  { abbr: 'SF', name: 'San Francisco 49ers', color: '#AA0000', color2: '#B3995D' },
  { abbr: 'TB', name: 'Tampa Bay Buccaneers', color: '#D50A0A', color2: '#34302B' },
  { abbr: 'TEN', name: 'Tennessee Titans', color: '#0C2340', color2: '#4B92DB' },
  { abbr: 'WAS', name: 'Washington Commanders', color: '#5A1414', color2: '#FFB612' },
  { abbr: 'OAK', name: 'Oakland Raiders', color: '#000000', color2: '#A5ACAF' },
  { abbr: 'SD', name: 'San Diego Chargers', color: '#0080C6', color2: '#FFC20E' },
  { abbr: 'STL', name: 'St. Louis Rams', color: '#003594', color2: '#FFA300' },
];

const BY_ABBR = new Map(TEAMS.map((t) => [t.abbr, t]));
const ALIASES: Record<string, string> = { LAR: 'LA', WSH: 'WAS', JAC: 'JAX' };

export function lookupTeam(abbr: string | null | undefined, entities: TeamEntity[] = []): TeamInfo | null {
  if (!abbr) return null;

  const key = abbr.toUpperCase();
  const fromResponse = entities.find((t) => t.abbr.toUpperCase() === key);
  const fallback = BY_ABBR.get(ALIASES[key] ?? key) ?? null;
  if (!fromResponse) return fallback;

  return {
    abbr: fromResponse.abbr,
    name: fromResponse.name,
    color: fromResponse.color ?? fallback?.color ?? '#64748b',
    color2: fromResponse.color2 ?? fallback?.color2 ?? '#94a3b8',
  };
}
