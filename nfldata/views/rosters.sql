-- One row per player per team per week they were on a roster.
CREATE OR REPLACE VIEW rosters AS
SELECT
    season, week, game_type, raw.current_team(team) AS team, gsis_id AS player_id, full_name, football_name,
    position, depth_chart_position, jersey_number, status, status_description_abbr,
    years_exp, rookie_year, entry_year, raw.current_team(draft_club) AS draft_club, draft_number, college,
    height, weight, birth_date
FROM raw.rosters_weekly;
