"""
Deterministic reading of a question before the model sees it.

Finds seasons (including relative phrases like "last season" or "last 3
years"), playoffs vs regular season, weeks, teams and player names, and
resolves players to ids. The model receives these as facts so it does not
guess what "this season" means or filter play-by-play by 'J.Allen'.
"""
import re
from dataclasses import dataclass, field
from typing import Optional

from query_engine.backend import DataBackend, PlayerCandidate

_YEAR = r"(?:19[5-9]\d|20[0-4]\d)"
_WORD_NUMBERS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}

_STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "in", "on", "at", "by", "for", "to", "from", "with", "vs", "versus", "v",
    "who", "what", "when", "which", "how", "many", "much", "did", "does", "do", "is", "was", "were", "has", "have",
    "had", "most", "least", "top", "best", "worst", "more", "fewer", "than", "since", "between", "through", "last",
    "this", "that", "season", "seasons", "year", "years", "game", "games", "week", "weeks", "career", "all", "time",
    "ever", "per", "average", "total", "show", "me", "list", "compare", "leaders", "leader", "led", "league", "nfl",
    "playoffs", "playoff", "postseason", "regular", "single", "his", "her", "their", "get", "got", "my", "same",
    "yards", "yard", "touchdowns", "touchdown", "tds", "td", "passing", "rushing", "receiving", "sacks", "sack",
    "interceptions", "interception", "ints", "receptions", "catches", "targets", "tackles", "points", "pass", "passes",
    "rush", "rushes", "carries", "attempts", "completion", "completions", "percentage", "rate", "epa", "air",
    "qb", "qbs", "quarterback", "quarterbacks", "rb", "wr", "te", "receiver", "receivers", "rusher", "rushers",
    "defender", "defense", "offense", "team", "teams", "record", "wins", "losses", "home", "away", "first", "down",
    "third", "fourth", "red", "zone", "drop", "dropbacks", "dropback", "minimum", "min", "least", "among", "players",
    "player", "with", "without", "after", "before", "over", "under", "lead", "leads", "fantasy", "ppr", "scored",
    "score", "threw", "throw", "thrown", "caught", "catch", "ran", "run", "sacked", "kicker", "kickers", "field",
    "goal", "goals", "made", "longest", "highest", "lowest", "fewest", "allowed", "per", "game", "so", "far",
    "current", "now", "today", "it", "be", "will", "win", "super", "bowl", "plays", "play", "mention", "description",
}

_POSITION_HINTS = (
    (re.compile(r"\b(pass(ing|er|es)?|threw|throw(n|s)?|completion|qb|quarterback|interceptions? thrown|dropbacks?|sacked)\b"), {"QB"}),
    (re.compile(r"\b(sacks|tackles?|tfl|pressures|qb hits)\b"), {"DE", "DT", "LB", "OLB", "ILB", "MLB", "DL", "EDGE", "CB", "S", "SS", "FS", "DB"}),
    (re.compile(r"\b(receiving|receptions|catches|caught|targets)\b"), {"WR", "TE", "RB"}),
    (re.compile(r"\b(field goals?|kicks?|kicker)\b"), {"K"}),
)


@dataclass(frozen=True)
class SeasonScope:
    first: Optional[int]
    last: Optional[int]
    source: str

    @property
    def label(self) -> str:
        if self.first is None and self.last is None:
            return "All seasons"
        if self.first == self.last:
            return str(self.first)
        if self.last is None:
            return f"{self.first} onward"
        return f"{self.first}–{self.last}"


@dataclass(frozen=True)
class TeamRef:
    abbr: str
    name: str
    matched: str


@dataclass(frozen=True)
class PlayerRef:
    mention: str
    player: PlayerCandidate


@dataclass(frozen=True)
class AmbiguousPlayer:
    mention: str
    candidates: list[PlayerCandidate]


@dataclass
class Analysis:
    seasons: Optional[SeasonScope] = None
    postseason: bool = False
    weeks: list[int] = field(default_factory=list)
    teams: list[TeamRef] = field(default_factory=list)
    players: list[PlayerRef] = field(default_factory=list)
    ambiguous: list[AmbiguousPlayer] = field(default_factory=list)


def _number(token: str) -> Optional[int]:
    if token.isdigit():
        return int(token)
    return _WORD_NUMBERS.get(token)


def parse_seasons(question: str, current: int) -> Optional[SeasonScope]:
    """Read the season range a question asks about, relative to the current season."""
    q = question.lower()

    m = re.search(rf"\b(?:from|between)\s+({_YEAR})\s+(?:to|and|through|thru|-)\s+({_YEAR})\b", q) \
        or re.search(rf"\b({_YEAR})\s*(?:-|–|to|through|thru)\s*({_YEAR})\b", q)
    if m:
        a, b = sorted((int(m.group(1)), int(m.group(2))))
        return SeasonScope(a, b, m.group(0))

    m = re.search(rf"\b(?:since|after)\s+({_YEAR})\b", q)
    if m:
        first = int(m.group(1)) + (1 if m.group(0).startswith("after") else 0)
        return SeasonScope(first, current, m.group(0))

    m = re.search(r"\b(?:last|past|previous)\s+(\d+|two|three|four|five|six|seven|eight|nine|ten)\s+(?:seasons|years)\b", q)
    if m:
        n = _number(m.group(1)) or 1
        return SeasonScope(current - n + 1, current, m.group(0))

    years = sorted({int(y) for y in re.findall(rf"\b({_YEAR})\b", q)})
    if len(years) == 1:
        return SeasonScope(years[0], years[0], str(years[0]))
    if len(years) > 1:
        return SeasonScope(years[0], years[-1], ", ".join(map(str, years)))

    m = re.search(r"'(\d{2})\b", q)
    if m:
        year = 2000 + int(m.group(1))
        return SeasonScope(year, year, m.group(0))

    m = re.search(r"\b(?:last|previous)\s+(?:season|year)\b", q)
    if m:
        return SeasonScope(current - 1, current - 1, m.group(0))

    m = re.search(r"\b(?:this|current)\s+(?:season|year)\b|\bso far\b|\bright now\b", q)
    if m:
        return SeasonScope(current, current, m.group(0))

    m = re.search(r"\b(?:all[- ]time|career|ever|in history)\b", q)
    if m:
        return SeasonScope(None, None, m.group(0))

    return None


def parse_postseason(question: str) -> bool:
    return bool(re.search(r"\b(playoffs?|postseason|post-season|wild ?card|divisional round|conference championship|super bowls?)\b", question.lower()))


def parse_weeks(question: str) -> list[int]:
    return sorted({int(w) for w in re.findall(r"\bweek\s+(\d{1,2})\b", question.lower()) if 1 <= int(w) <= 22})


def position_hint(question: str) -> set[str]:
    """Positions the question's stat words point to, e.g. 'passing yards' -> QB."""
    q = question.lower()
    hints: set[str] = set()
    for pattern, positions in _POSITION_HINTS:
        if pattern.search(q):
            hints |= positions

    return hints


class TeamIndex:
    """Maps team names, nicknames, cities and abbreviations to current abbreviations."""

    def __init__(self, rows: list[dict], active: set[str]):
        self._by_phrase: dict[str, tuple[str, str]] = {}
        self._abbrs: dict[str, tuple[str, str]] = {}
        city_counts: dict[str, set[str]] = {}

        for row in rows:
            abbr, name, nick = row["team_abbr"], row["team_name"], row["team_nick"]
            if active and abbr not in active:
                continue

            self._abbrs[abbr] = (abbr, name)
            self._by_phrase[name.lower()] = (abbr, name)
            self._by_phrase[nick.lower()] = (abbr, name)
            city = name[: -len(nick)].strip().lower() if name.endswith(nick) else ""
            if city:
                city_counts.setdefault(city, set()).add(abbr)

        for city, abbrs in city_counts.items():
            if len(abbrs) == 1:
                abbr = next(iter(abbrs))
                self._by_phrase.setdefault(city, self._abbrs[abbr])

    def find(self, question: str) -> list[TeamRef]:
        """Longest phrases first; bare abbreviations only when written in capitals (so 'no' is not New Orleans)."""
        found: dict[str, tuple[int, TeamRef]] = {}
        lowered = question.lower()
        taken = [False] * len(question)

        for phrase in sorted(self._by_phrase, key=len, reverse=True):
            for m in re.finditer(rf"\b{re.escape(phrase)}(?:'s|s')?\b", lowered):
                if any(taken[m.start():m.end()]):
                    continue
                for i in range(m.start(), m.end()):
                    taken[i] = True
                abbr, name = self._by_phrase[phrase]
                found.setdefault(abbr, (m.start(), TeamRef(abbr, name, question[m.start():m.end()])))

        for m in re.finditer(r"\b[A-Z]{2,3}\b", question):
            if m.group(0) in self._abbrs and not any(taken[m.start():m.end()]):
                abbr, name = self._abbrs[m.group(0)]
                found.setdefault(abbr, (m.start(), TeamRef(abbr, name, m.group(0))))

        return [ref for _, ref in sorted(found.values(), key=lambda item: item[0])]

    def phrases(self) -> set[str]:
        return set(self._by_phrase)


def _tokens(question: str) -> list[tuple[str, int, int]]:
    """Word tokens with their character spans; keeps internal . ' - so 'T.J.', "Ja'Marr", 'Amon-Ra' survive."""
    return [(m.group(0), m.start(), m.end()) for m in re.finditer(r"[A-Za-z0-9][A-Za-z0-9.'’\-]*[A-Za-z0-9.]|[A-Za-z]", question)]


def _clean(token: str) -> str:
    token = re.sub(r"(?:'s|’s|s')$", "", token)
    return token.strip(".").lower()


def _rerank(candidates: list[PlayerCandidate], positions: set[str]) -> Optional[PlayerCandidate]:
    """Among close candidates, keep the single one whose position fits the question's stat words."""
    if not positions:
        return None

    fitting = [c for c in candidates if (c.position or "").upper() in positions]
    if len(fitting) == 1:
        return fitting[0]

    return None


_PINNED = re.compile(r"((?:[A-Z][A-Za-z.'’\-]*\s){0,3}[A-Z][A-Za-z.'’\-]*) \(([A-Z]{1,4}), ([A-Z]{2,3})\)")


def _pinned_players(question: str, backend: DataBackend) -> list[tuple[int, int, PlayerCandidate]]:
    """Names written as 'Josh Allen (QB, BUF)', the form our clarify options use, resolved by position and team.

    The capitalized run before the parenthesis may include a leading word such as 'Did',
    so shorter tails of it are tried until one resolves.
    """
    found = []
    for m in _PINNED.finditer(question):
        words = m.group(1).split()
        for skip in range(len(words) - 1):
            match = backend.resolve_player(" ".join(words[skip:]), season=None)
            fitting = [c for c in match.candidates if (c.position or "").upper() == m.group(2) and (c.team or "").upper() == m.group(3)]
            if len(fitting) == 1:
                start = m.start(1) + m.group(1).index(words[skip])
                found.append((start, m.end(), fitting[0]))
                break

    return found


def find_players(question: str, backend: DataBackend, season: Optional[int], skip_words: set[str]) -> tuple[list[PlayerRef], list[AmbiguousPlayer]]:
    """Scan 3-, 2- then 1-word spans for player names, longest first, never reusing a word.

    One-word spans count only when capitalized and an exact alias (a last name),
    so ordinary words never fuzzy-match a player.
    """
    tokens = _tokens(question)
    used = [False] * len(tokens)
    resolved: list[PlayerRef] = []
    ambiguous: list[AmbiguousPlayer] = []
    positions = position_hint(question)
    seen_ids: set[str] = set()

    for start, end, player in _pinned_players(question, backend):
        for j, (_, t_start, t_end) in enumerate(tokens):
            if t_start < end and t_end > start:
                used[j] = True
        if player.player_id not in seen_ids:
            seen_ids.add(player.player_id)
            resolved.append(PlayerRef(question[start:end], player))

    for size in (3, 2, 1):
        for i in range(len(tokens) - size + 1):
            if any(used[i:i + size]):
                continue

            words = [_clean(t[0]) for t in tokens[i:i + size]]
            if any(w in _STOPWORDS or w in skip_words or w.isdigit() for w in words):
                continue
            if size == 1 and (len(words[0]) < 3 or not tokens[i][0][0].isupper()):
                continue

            mention = " ".join(re.sub(r"(?:'s|’s|s')$", "", t[0]) for t in tokens[i:i + size])
            match = backend.resolve_player(mention, season=season)
            candidates = [c for c in match.candidates if c.exact] if size == 1 else match.candidates
            if not candidates:
                continue

            best = match.best if match.best in candidates else _rerank(candidates, positions)
            for j in range(i, i + size):
                used[j] = True

            if best is None:
                fits_first = sorted(candidates, key=lambda c: (c.position or "").upper() not in positions)
                ambiguous.append(AmbiguousPlayer(mention, fits_first[:4]))
            elif best.player_id not in seen_ids:
                seen_ids.add(best.player_id)
                resolved.append(PlayerRef(mention, best))

    return resolved, ambiguous


def analyze(question: str, backend: DataBackend, teams: TeamIndex, current_season: int) -> Analysis:
    seasons = parse_seasons(question, current_season)
    found_teams = teams.find(question)
    team_words = {w for phrase in teams.phrases() for w in phrase.split()}
    single_season = seasons.first if seasons and seasons.first == seasons.last else None
    players, ambiguous = find_players(question, backend, single_season, team_words)

    return Analysis(
        seasons=seasons,
        postseason=parse_postseason(question),
        weeks=parse_weeks(question),
        teams=found_teams,
        players=players,
        ambiguous=ambiguous,
    )
