-- One row per player per game played, with nflverse box-score and advanced stats.
CREATE OR REPLACE VIEW player_game AS
SELECT * EXCLUDE (headshot_url)
FROM raw.player_stats_week;
