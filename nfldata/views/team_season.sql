-- One row per team per season per season_type, with record and points from played games.
CREATE OR REPLACE VIEW team_season AS
WITH record AS (
    SELECT
        season,
        season_type,
        team,
        count(*) FILTER (WHERE outcome = 'W') AS wins,
        count(*) FILTER (WHERE outcome = 'L') AS losses,
        count(*) FILTER (WHERE outcome = 'T') AS ties,
        sum(points_for) AS points_for,
        sum(points_against) AS points_against
    FROM team_game
    WHERE outcome IS NOT NULL
    GROUP BY ALL
)

SELECT
    s.*,
    r.wins, r.losses, r.ties, r.points_for, r.points_against,
    r.points_for - r.points_against AS point_differential
FROM raw.team_stats_season AS s
LEFT JOIN record AS r USING (season, season_type, team);
