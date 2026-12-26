-- Bronze: what the files say, record by record, with where and when it was read.
-- `record` is the source object as JSON. Passes are the one exception (4 million rows): they are stored in
-- columns, still untyped where the source is loose, because JSON text for them would be ten times larger.
CREATE SCHEMA IF NOT EXISTS meta;
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;

CREATE TABLE IF NOT EXISTS bronze.source_files (
  path VARCHAR PRIMARY KEY, kind VARCHAR NOT NULL, competition VARCHAR NOT NULL,
  sha256 VARCHAR NOT NULL, bytes BIGINT NOT NULL, loaded_at TIMESTAMP NOT NULL, run_id VARCHAR NOT NULL);

CREATE TABLE IF NOT EXISTS bronze.competitions     (path VARCHAR, competition VARCHAR, row_no INTEGER, record JSON);
CREATE TABLE IF NOT EXISTS bronze.season_matches   (path VARCHAR, competition VARCHAR, season VARCHAR, row_no INTEGER, record JSON);
CREATE TABLE IF NOT EXISTS bronze.season_standings (path VARCHAR, competition VARCHAR, season VARCHAR, row_no INTEGER, record JSON);
CREATE TABLE IF NOT EXISTS bronze.season_players   (path VARCHAR, competition VARCHAR, season VARCHAR, row_no INTEGER, record JSON);
CREATE TABLE IF NOT EXISTS bronze.season_shots     (path VARCHAR, competition VARCHAR, season VARCHAR, row_no INTEGER, record JSON);
CREATE TABLE IF NOT EXISTS bronze.match_headers    (path VARCHAR, competition VARCHAR, match_id VARCHAR, row_no INTEGER, record JSON);
CREATE TABLE IF NOT EXISTS bronze.match_shots      (path VARCHAR, competition VARCHAR, match_id VARCHAR, row_no INTEGER, record JSON);
CREATE TABLE IF NOT EXISTS bronze.match_goals      (path VARCHAR, competition VARCHAR, match_id VARCHAR, row_no INTEGER, record JSON);
CREATE TABLE IF NOT EXISTS bronze.match_lineups    (path VARCHAR, competition VARCHAR, match_id VARCHAR, row_no INTEGER, record JSON);
CREATE TABLE IF NOT EXISTS bronze.match_passes (
  path VARCHAR, competition VARCHAR, match_id VARCHAR, row_no INTEGER,
  team VARCHAR, player VARCHAR, recv VARCHAR, "min" INTEGER, sec INTEGER,
  x DOUBLE, y DOUBLE, ex DOUBLE, ey DOUBLE,
  ok BOOLEAN, "key" BOOLEAN, assist BOOLEAN, "cross" BOOLEAN, through BOOLEAN, prog BOOLEAN);

-- What was built, from what: the memory that lets a second run skip everything that did not change.
CREATE TABLE IF NOT EXISTS meta.model_state (
  model VARCHAR PRIMARY KEY, fingerprint VARCHAR NOT NULL, row_count BIGINT, built_at TIMESTAMP, seconds DOUBLE);
