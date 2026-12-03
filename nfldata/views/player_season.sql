-- One row per player per season per season_type (REG or POST).
CREATE OR REPLACE VIEW player_season AS
SELECT * EXCLUDE (headshot_url) RENAME (recent_team AS team)
FROM raw.player_stats_season;
