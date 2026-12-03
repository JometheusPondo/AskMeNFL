-- One row per team per game, nflverse team stats joined to the final score.
CREATE OR REPLACE VIEW team_game AS
SELECT
    t.*,
    CASE WHEN g.home_team = t.team THEN 'home' ELSE 'away' END AS home_away,
    CASE WHEN g.home_team = t.team THEN g.home_score ELSE g.away_score END AS points_for,
    CASE WHEN g.home_team = t.team THEN g.away_score ELSE g.home_score END AS points_against,
    CASE
        WHEN g.home_score IS NULL THEN NULL
        WHEN g.home_score = g.away_score THEN 'T'
        WHEN (g.home_team = t.team) = (g.home_score > g.away_score) THEN 'W'
        ELSE 'L'
    END AS outcome
FROM raw.team_stats_week AS t
LEFT JOIN games AS g USING (game_id);
