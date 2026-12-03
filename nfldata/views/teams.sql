-- One row per franchise abbreviation, including historical ones.
CREATE OR REPLACE VIEW teams AS
SELECT
    team_abbr, team_name, team_nick, team_conf, team_division,
    team_color, team_color2, team_logo_espn, team_wordmark
FROM raw.teams;
