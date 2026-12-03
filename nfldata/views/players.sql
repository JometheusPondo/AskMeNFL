-- One row per player (gsis_id), with games played in the loaded seasons for ranking name matches.
CREATE OR REPLACE VIEW players AS
WITH activity AS (
    SELECT
        player_id,
        count(*) AS games_played,
        max(season) AS last_season_played,
        arg_max(team, season * 100 + week) AS last_team
    FROM raw.player_stats_week
    GROUP BY player_id
)

SELECT
    p.gsis_id AS player_id,
    p.display_name, p.first_name, p.last_name, p.football_name, p.short_name, p.suffix,
    p.position, p.position_group,
    coalesce(a.last_team, raw.current_team(p.latest_team)) AS team,
    p.status, p.jersey_number, p.birth_date, p.height, p.weight, p.college_name,
    p.rookie_season, p.last_season, p.years_of_experience,
    p.draft_year, p.draft_round, p.draft_pick, raw.current_team(p.draft_team) AS draft_team,
    p.headshot AS headshot_url,
    coalesce(a.games_played, 0) AS games_played,
    a.last_season_played
FROM raw.players AS p
LEFT JOIN activity AS a ON a.player_id = p.gsis_id
WHERE p.gsis_id IS NOT NULL;
