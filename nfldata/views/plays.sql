-- One row per play (including no-plays, timeouts and end-of-quarter rows) from nflverse play-by-play.
CREATE OR REPLACE VIEW plays AS
SELECT
    play_id, game_id, season, season_type, week, game_date,
    home_team, away_team, raw.current_team(posteam) AS posteam, raw.current_team(defteam) AS defteam,
    posteam_type,

    qtr, down, ydstogo, yardline_100, goal_to_go, time,
    game_seconds_remaining, half_seconds_remaining, quarter_seconds_remaining,
    drive, fixed_drive, fixed_drive_result, drive_play_count, drive_time_of_possession,
    series, series_success,
    score_differential, posteam_score, defteam_score,
    posteam_timeouts_remaining, defteam_timeouts_remaining,

    "desc", play_type, yards_gained, shotgun, no_huddle,
    qb_dropback, qb_scramble, qb_kneel, qb_spike,
    pass, rush, pass_attempt, rush_attempt, complete_pass, incomplete_pass,
    interception, sack, qb_hit, touchdown, pass_touchdown, rush_touchdown, return_touchdown,
    first_down, first_down_pass, first_down_rush, first_down_penalty,
    third_down_converted, third_down_failed, fourth_down_converted, fourth_down_failed,
    fumble, fumble_lost, safety, tackled_for_loss,
    penalty, penalty_team, penalty_type, penalty_yards, penalty_player_id, penalty_player_name,
    special_teams_play, play_deleted, aborted_play,

    pass_length, pass_location, air_yards, yards_after_catch,
    passing_yards, receiving_yards, rushing_yards, run_location, run_gap,

    field_goal_attempt, field_goal_result, kick_distance, extra_point_result,
    two_point_attempt, two_point_conv_result, punt_attempt, kickoff_attempt,
    return_team, return_yards,

    passer_id, passer, rusher_id, rusher, receiver_id, receiver,
    passer_player_id, passer_player_name, receiver_player_id, receiver_player_name,
    rusher_player_id, rusher_player_name,
    interception_player_id, interception_player_name,
    sack_player_id, sack_player_name,
    half_sack_1_player_id, half_sack_1_player_name, half_sack_2_player_id, half_sack_2_player_name,
    kicker_player_id, kicker_player_name, punter_player_id, punter_player_name,
    td_team, td_player_id, td_player_name,

    ep, epa, qb_epa, air_epa, yac_epa, success,
    wp, def_wp, home_wp, wpa,
    cp, cpoe, xpass, pass_oe, xyac_mean_yardage,

    home_score, away_score, result, total, spread_line, total_line, div_game,
    roof, surface, temp, wind, weather, stadium, home_coach, away_coach
FROM raw.pbp;
