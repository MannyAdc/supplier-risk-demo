"""Find 10-K filings in SEC data.sec.gov submissions JSON."""
from dataclasses import asdict, dataclass

ARCHIVE_BASE = "https://www.sec.gov/Archives/edgar/data"


@dataclass(frozen=True)
class Filing:
    ticker: str
    company: str
    cik: int
    accession: str      # for example 0000320193-25-000079
    filing_date: str    # YYYY-MM-DD
    report_date: str    # fiscal year end, YYYY-MM-DD
    primary_document: str

    @property
    def url(self) -> str:
        folder = self.accession.replace("-", "")
        return f"{ARCHIVE_BASE}/{self.cik}/{folder}/{self.primary_document}"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["url"] = self.url
        return d


def cik_for_ticker(tickers_json: dict, ticker: str):
    """Return (cik, company name) for a ticker from company_tickers.json, or raise KeyError."""
    for row in tickers_json.values():
        if row["ticker"].upper() == ticker.upper():
            return int(row["cik_str"]), row["title"]
    raise KeyError(f"Ticker not found in company_tickers.json: {ticker}")


def tenk_rows(columns: dict, cik: int, ticker: str, company: str) -> list:
    """All plain 10-K rows (not 10-K/A) from one columnar block of filings."""
    rows = []
    for i, form in enumerate(columns["form"]):
        if form == "10-K":
            rows.append(Filing(
                ticker=ticker,
                company=company,
                cik=cik,
                accession=columns["accessionNumber"][i],
                filing_date=columns["filingDate"][i],
                report_date=columns["reportDate"][i],
                primary_document=columns["primaryDocument"][i],
            ))
    return rows


def newest(rows: list, count: int) -> list:
    return sorted(rows, key=lambda f: f.filing_date, reverse=True)[:count]


def latest_10k_filings(submissions: dict, ticker: str, company: str, count: int = 2) -> list:
    """The `count` most recent plain 10-K filings in the 'recent' block.

    The recent block holds at least one year or 1,000 filings, whichever is more
    (SEC EDGAR APIs page, read 24 Nov 2026). Very active filers (for example banks
    that issue many notes) can have fewer than two 10-Ks in it. Then use
    older_files() and tenk_rows() on those files.
    """
    cik = int(submissions["cik"])
    return newest(tenk_rows(submissions["filings"]["recent"], cik, ticker, company), count)


def older_files(submissions: dict) -> list:
    """Names of the extra history files, newest first."""
    files = submissions["filings"].get("files", [])
    return [f["name"] for f in sorted(files, key=lambda f: f["filingTo"], reverse=True)]
