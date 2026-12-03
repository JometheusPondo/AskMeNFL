-- One row per scheduled or played game.
CREATE OR REPLACE VIEW games AS
SELECT
    game_id, season, game_type,
    CASE WHEN game_type = 'REG' THEN 'REG' ELSE 'POST' END AS season_type,
    week, gameday, weekday, gametime,
    raw.current_team(away_team) AS away_team, away_score,
    raw.current_team(home_team) AS home_team, home_score, location, result, total, overtime,
    away_rest, home_rest, div_game,
    spread_line, total_line, away_moneyline, home_moneyline,
    roof, surface, temp, wind, stadium,
    away_qb_id, away_qb_name, home_qb_id, home_qb_name,
    away_coach, home_coach, referee,
    home_score IS NOT NULL AS is_played
FROM raw.schedules;
