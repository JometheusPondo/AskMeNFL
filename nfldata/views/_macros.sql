-- Map relocated franchises and roster-feed codes to the current abbreviation, so every view agrees.
CREATE OR REPLACE MACRO raw.current_team(t) AS CASE t
    WHEN 'OAK' THEN 'LV'
    WHEN 'SD' THEN 'LAC'
    WHEN 'STL' THEN 'LA'
    WHEN 'SL' THEN 'LA'
    WHEN 'ARZ' THEN 'ARI'
    WHEN 'BLT' THEN 'BAL'
    WHEN 'CLV' THEN 'CLE'
    WHEN 'HST' THEN 'HOU'
    WHEN '' THEN NULL
    ELSE t
END;
