import json
import time

from datetime import date
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from dotenv import dotenv_values



SEC_INDEX_URL = "https://www.sec.gov/Archives/edgar/full-index"


def get_recent_quarter(number_of_quarters=4):
    today = date.today()
    current_year = today.year
    current_quarter = ((today.month - 1) // 3) + 1

    quarters = []

    for _ in range(number_of_quarters):
        quarters.append((current_year, current_quarter))

        current_quarter -= 1

        if current_quarter == 0:
            current_quarter = 4
            current_year -= 1

    return quarters


def download_index(year, quarter, user_agent) -> str | None:
    url = f"{SEC_INDEX_URL}/{year}/QTR{quarter}/master.idx"

    request = Request(
        url,
        headers={
            "User-Agent": user_agent,
        },
    )

    try:
        with urlopen(request, timeout=60) as response:
            return response.read().decode("latin-1")

    except HTTPError as error:
        if error.code == 404:
            print(f"Index not available: {year} Q{quarter}")
            return None

        raise


def parse_10k_filings(index_text):
    filings = []

    for line in index_text.splitlines():
        if "|" not in line:
            continue

        parts = [
            part.strip()
            for part in line.split("|", 4)
        ]

        if len(parts) != 5:
            continue

        cik, company_name, form_type, filed_date, filename = parts

        if form_type != "10-K":
            continue

        filings.append({
            "cik": cik.zfill(10),
            "company_name": company_name,
            "form": form_type,
            "filed": filed_date,
            "filename": filename,
            "filing_url": (
                f"https://www.sec.gov/Archives/{filename}"
            ),
        })

    return filings


def keep_latest_filing_per_company(filings):
    latest_by_cik = {}

    for filing in filings:
        cik = filing["cik"]

        if (
            cik not in latest_by_cik
            or filing["filed"] > latest_by_cik[cik]["filed"]
        ):
            latest_by_cik[cik] = filing

    return sorted(
        latest_by_cik.values(),
        key=lambda record:record["filed"],
        reverse=True,
    )


def main():
    project_directory = Path(__file__).resolve().parent
    settings = dotenv_values(project_directory / ".env")

    user_agent = settings.get("SEC_IDENTITY")

    if not user_agent:
        raise RuntimeError(
            "SEC_IDENTITY is missing from .env"
        )

    all_filings = []

    for year, quarter in get_recent_quarter(4):
        print(f"Reading SEC index for {year} Q{quarter}...")

        index_text = download_index(
            year,
            quarter,
            user_agent
        )

        if index_text is None:
            continue

        quarter_filings = parse_10k_filings(index_text)
        all_filings.extend(quarter_filings)

        print(
            f"Found {len(quarter_filings)} 10-K filings"
            f"for {year} Q{quarter}."
        )

        time.sleep(0.25)

    latest_filings = keep_latest_filing_per_company(all_filings)

    output_directory = project_directory / "data"
    output_directory.mkdir(exist_ok=True)

    output_file = output_directory / "filing_queue.json"

    output_file.write_text(
        json.dumps(latest_filings, indent=2),
        encoding="utf-8"
    )

    print(f"\nUnique companies: {len(latest_filings)}")
    print(f"Saved filing queue to: {output_file}")


if __name__ == "__main__":
    main()