import { useState } from 'react';

import type { Entities, PlayerEntity, TeamEntity } from '@/api/contract';
import { lookupTeam } from '@/lib/teams';

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
}

function PlayerCard({ player, teams }: { player: PlayerEntity; teams: TeamEntity[] }) {
  const [imageFailed, setImageFailed] = useState(false);
  const team = lookupTeam(player.team, teams);
  const stripe = team?.color ?? 'var(--border)';
  const meta = [player.position, team?.name ?? player.team].filter(Boolean).join(' · ');

  return (
    <li className="flex min-w-0 items-center gap-3 overflow-hidden rounded-xl border border-border bg-surface pr-4">
      <span className="h-14 w-1.5 shrink-0" style={{ background: stripe }} aria-hidden="true" />
      {player.headshot_url && !imageFailed ? (
        <img
          src={player.headshot_url}
          alt=""
          loading="lazy"
          onError={() => setImageFailed(true)}
          className="h-10 w-10 shrink-0 rounded-full bg-surface-2 object-cover object-top"
        />
      ) : (
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-surface-2 text-xs font-semibold text-muted">
          {initials(player.name)}
        </span>
      )}
      <span className="min-w-0">
        <span className="block truncate text-sm font-semibold">{player.name}</span>
        {meta && <span className="block truncate text-xs text-muted">{meta}</span>}
      </span>
    </li>
  );
}

function TeamCard({ team }: { team: TeamEntity }) {
  const info = lookupTeam(team.abbr, [team]);
  return (
    <li className="flex items-center gap-3 rounded-xl border border-border bg-surface py-2 pr-4 pl-2">
      {team.logo_url ? (
        <img src={team.logo_url} alt="" loading="lazy" className="h-10 w-10 object-contain" />
      ) : (
        <span
          className="flex h-10 w-10 items-center justify-center rounded-lg text-xs font-bold text-white"
          style={{ background: info?.color ?? 'var(--muted)' }}
        >
          {team.abbr}
        </span>
      )}
      <span className="text-sm font-semibold">{team.name}</span>
    </li>
  );
}

const MAX_CARDS = 6;

// The players and teams the answer is about, with team colors and headshots when the server provides them.
export function EntityStrip({ entities }: { entities: Entities }) {
  const players = entities.players.slice(0, MAX_CARDS);
  const teams = players.length ? [] : entities.teams.slice(0, MAX_CARDS);
  if (players.length === 0 && teams.length === 0) return null;

  return (
    <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3" aria-label="Players and teams in this answer">
      {players.map((p) => (
        <PlayerCard key={p.gsis_id} player={p} teams={entities.teams} />
      ))}
      {teams.map((t) => (
        <TeamCard key={t.abbr} team={t} />
      ))}
    </ul>
  );
}
