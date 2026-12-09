-- Tables for the filings demo. Safe to run again (IF NOT EXISTS everywhere).
-- Applied by scripts/load_db.py. Vector indexes are built after loading, by
-- scripts/embed_chunks.py, because HNSW builds faster on a full table.
-- deploy/boot.sh also applies this file on the AWS server after every good restore,
-- so every statement must be safe to run again on a database that has data. A new
-- column on an existing table needs its own ALTER TABLE ... ADD COLUMN IF NOT EXISTS:
-- a column added inside CREATE TABLE IF NOT EXISTS never reaches an existing table.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS filings (
    accession     text PRIMARY KEY,
    ticker        text NOT NULL,
    company       text NOT NULL,
    cik           integer NOT NULL,
    fiscal_year   integer NOT NULL,
    report_date   date NOT NULL,
    filing_date   date NOT NULL,
    url           text NOT NULL,
    sha256        text NOT NULL,
    text          text NOT NULL       -- plain text from htmltext.py; quotes are checked against this
);

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id      text PRIMARY KEY,   -- accession:seq
    accession     text NOT NULL REFERENCES filings(accession),
    ticker        text NOT NULL,
    fiscal_year   integer NOT NULL,
    seq           integer NOT NULL,
    item          text NOT NULL,      -- '1A', '7', '8', 'cover', 'other'
    item_title    text NOT NULL,
    item_method   text NOT NULL,      -- headings, relocated, cross_reference_index
    char_start    integer NOT NULL,
    char_end      integer NOT NULL,
    text          text NOT NULL,
    tsv           tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
    emb_256       vector(256),
    emb_1024      vector(1024)
);

CREATE INDEX IF NOT EXISTS chunks_filter_idx ON chunks (ticker, fiscal_year, item);
CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON chunks USING gin (tsv);

-- XBRL facts from the SEC companyfacts API. Used as the answer key for numeric
-- questions, and later as a tool.
CREATE TABLE IF NOT EXISTS xbrl_facts (
    ticker        text NOT NULL,
    cik           integer NOT NULL,
    taxonomy      text NOT NULL,      -- us-gaap, dei, ifrs-full
    concept       text NOT NULL,      -- e.g. Revenues
    label         text,
    unit          text NOT NULL,      -- USD, shares, USD/shares
    value         numeric NOT NULL,
    period_start  date,
    period_end    date NOT NULL,
    fy            integer,
    fp            text,
    form          text,
    filed         date,
    accession     text,
    frame         text
);

-- Look facts up by period, not by fy: in companyfacts, fy is the fiscal year of
-- the filing, so one 10-K reports three years of values under the same fy.
CREATE INDEX IF NOT EXISTS xbrl_period_idx ON xbrl_facts (ticker, concept, period_end);

-- Token use of embedding runs, so cost claims come from measured counts.
CREATE TABLE IF NOT EXISTS embedding_runs (
    run_id        serial PRIMARY KEY,
    model         text NOT NULL,
    dimensions    integer NOT NULL,
    started_at    timestamptz NOT NULL DEFAULT now(),
    finished_at   timestamptz,
    chunks        integer NOT NULL DEFAULT 0,
    input_tokens  bigint NOT NULL DEFAULT 0,
    status        text NOT NULL DEFAULT 'running'
);

-- Spending of the live service (M3, research R8). A row is written with the worst case
-- when a call is reserved, and updated to the real cost after the call, so open
-- reservations count in the totals too. Money is in whole micro-dollars, like RunBudget.
CREATE TABLE IF NOT EXISTS spend_log (
    id            bigserial PRIMARY KEY,
    at            timestamptz NOT NULL DEFAULT now(),
    level         text NOT NULL,      -- '0' to '4', or 'search' (Level 4 keeps the kind 'level3', D80)
    kind          text NOT NULL CHECK (kind IN ('answer', 'level3', 'embedding')),
    cost_micro    bigint NOT NULL CHECK (cost_micro >= 0)
);
CREATE INDEX IF NOT EXISTS spend_log_at_idx ON spend_log (at);

-- Financial standing ratios for the company profiles (M4, specs/003-company-risk-profiles,
-- data-model.md). Made by scripts/build_ratios.py from xbrl_facts, no model. Written on the
-- laptop only. The server gets the table empty and never reads it: the pages read the
-- profiles.json snapshot. There is no score or rating column (FR-012).
CREATE TABLE IF NOT EXISTS standing_ratios (
    ticker        text NOT NULL,
    fiscal_year   integer NOT NULL,
    ratio         text NOT NULL CHECK (ratio IN ('acid', 'operating_margin', 'net_debt_to_ebitda',
                                                 'interest_cover', 'fcf_to_net_debt')),
    accession     text NOT NULL,      -- the 10-K the inputs come from
    report_date   date NOT NULL,
    status        text NOT NULL CHECK (status IN ('ok', 'not_reported', 'not_meaningful', 'not_applicable')),
    value         numeric,
    reason        text,
    note          text,
    inputs        jsonb NOT NULL,
    formula       text NOT NULL,
    PRIMARY KEY (ticker, fiscal_year, ratio),
    CHECK ((status = 'ok') = (value IS NOT NULL)),
    CHECK (status = 'ok' OR reason IS NOT NULL)
);

-- Item 1A risk headings and the year compare (M4 task 3, data-model.md, research R2). Made by
-- scripts/build_risk_changes.py from the raw HTML, no model. Laptop only, like standing_ratios.
CREATE TABLE IF NOT EXISTS risk_headings (
    ticker        text NOT NULL,
    accession     text NOT NULL,
    fiscal_year   integer NOT NULL,
    position      integer NOT NULL,   -- where it starts in filings.text
    text          text NOT NULL,
    PRIMARY KEY (accession, position)
);

CREATE TABLE IF NOT EXISTS risk_changes (
    ticker        text NOT NULL,
    kind          text NOT NULL CHECK (kind IN ('added', 'removed')),
    heading_text  text NOT NULL,      -- the quote shown for the change (FR-008)
    fiscal_year   integer NOT NULL,   -- the filing the heading appears in
    accession     text NOT NULL,
    similarity    numeric NOT NULL,   -- best word overlap with the other year's headings
    check_passed  boolean NOT NULL    -- the existing quote check on that filing
);

CREATE TABLE IF NOT EXISTS risk_compare_status (
    ticker        text PRIMARY KEY,
    status        text NOT NULL CHECK (status IN ('compared', 'not_compared')),
    reason        text,
    unchanged     integer NOT NULL,   -- headings with the same text in both years
    total         integer NOT NULL,   -- headings in the year with more
    CHECK (status = 'compared' OR reason IS NOT NULL)
);

-- Company risk profiles (M4 task 4, data-model.md, research R3). Written by
-- scripts/build_profiles.py on the laptop. The server creates them from this file and never
-- reads them. The pages read the profiles.json snapshot.
CREATE TABLE IF NOT EXISTS profile_runs (
    run_id        text PRIMARY KEY,   -- YYYYMMDD_HHMMSS, from the clock
    started_at    timestamptz NOT NULL,
    finished_at   timestamptz,        -- empty when the run stopped at an error
    model_setting text NOT NULL,      -- the setting's name, never a model id
    dry_run       boolean NOT NULL,
    input_tokens  integer NOT NULL DEFAULT 0,
    output_tokens integer NOT NULL DEFAULT 0,
    cost_usd      numeric NOT NULL DEFAULT 0,
    error         text,
    filings_done  integer NOT NULL DEFAULT 0,
    quotes_total  integer NOT NULL DEFAULT 0,
    quotes_passed integer NOT NULL DEFAULT 0,
    problems      integer NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS risk_themes (
    theme_id      bigserial PRIMARY KEY,
    run_id        text NOT NULL REFERENCES profile_runs(run_id),
    ticker        text NOT NULL,
    accession     text NOT NULL,
    fiscal_year   integer NOT NULL,
    position      integer NOT NULL CHECK (position BETWEEN 1 AND 8),
    title         text NOT NULL CHECK (length(title) <= 80),
    summary       text NOT NULL,
    UNIQUE (run_id, accession, position)
);

CREATE TABLE IF NOT EXISTS named_parties (
    party_id      bigserial PRIMARY KEY,
    run_id        text NOT NULL REFERENCES profile_runs(run_id),
    ticker        text NOT NULL,
    accession     text NOT NULL,
    name          text NOT NULL,
    role          text NOT NULL CHECK (role IN ('supplier', 'customer'))
);

CREATE TABLE IF NOT EXISTS profile_quotes (
    quote_id      bigserial PRIMARY KEY,
    theme_id      bigint REFERENCES risk_themes(theme_id),
    party_id      bigint REFERENCES named_parties(party_id),
    text          text NOT NULL,      -- as the model returned it
    check_passed  boolean NOT NULL,   -- the existing quote check, unchanged
    item          text CHECK (item IS NULL OR item = '1A'),   -- inside the Item 1A text given
    CHECK ((theme_id IS NULL) <> (party_id IS NULL))
);
