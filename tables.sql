-- Fixed fixture. Keep every relation, including the foreign keys, in this session.
CREATE TEMP TABLE teams (
    id text PRIMARY KEY,
    name text NOT NULL,
    events jsonb NOT NULL
) ON COMMIT DROP;

CREATE TEMP TABLE players (
    id text PRIMARY KEY,
    name text NOT NULL,
    events jsonb NOT NULL
) ON COMMIT DROP;

CREATE TEMP TABLE seasons (
    club text NOT NULL REFERENCES pg_temp.teams,
    season text NOT NULL,
    division text NOT NULL,
    events jsonb NOT NULL,
    PRIMARY KEY (club, season)
) ON COMMIT DROP;

CREATE TEMP TABLE registrations (
    club text NOT NULL,
    season text NOT NULL,
    registration_no bigint NOT NULL,
    player text NOT NULL REFERENCES pg_temp.players,
    shirt smallint NOT NULL CHECK (shirt BETWEEN 1 AND 99),
    position text NOT NULL,
    starts text NOT NULL,
    ends text,
    events jsonb NOT NULL,
    PRIMARY KEY (club, season, registration_no),
    FOREIGN KEY (club, season) REFERENCES pg_temp.seasons
) ON COMMIT DROP;

CREATE TEMP TABLE matches (
    id text PRIMARY KEY,
    home text NOT NULL REFERENCES pg_temp.teams,
    away text NOT NULL REFERENCES pg_temp.teams,
    kickoff text NOT NULL,
    events jsonb NOT NULL,
    CHECK (home <> away)
) ON COMMIT DROP;

CREATE TEMP TABLE appearances (
    game text NOT NULL REFERENCES pg_temp.matches,
    appearance_no bigint NOT NULL,
    club text NOT NULL,
    season text NOT NULL,
    registration_no bigint NOT NULL,
    shirt smallint NOT NULL CHECK (shirt BETWEEN 1 AND 99),
    goals bigint NOT NULL CHECK (goals >= 0),
    events jsonb NOT NULL,
    PRIMARY KEY (game, appearance_no),
    FOREIGN KEY (club, season, registration_no) REFERENCES pg_temp.registrations
) ON COMMIT DROP;
