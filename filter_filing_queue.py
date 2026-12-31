import argparse
import json
import time

from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from dotenv import dotenv_values

SEC_SUBMISSION_URL = "https://data.sec.gov/submissions"
EXCLUDED_SICS = {"6770", "6189"}
US_STATE_CODES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE",
    "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS",
    "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS",
    "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY",
    "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV",
    "WI", "WY", "DC",
    "US", "USA",
}


def load_submission(cik, user_agent, cache_directory):
    cache_file = cache_directory / f"CIK{cik}.json"

    if cache_file.exists():
        return json.loads(
            cache_file.read_text(encoding="utf-8")
        )

    url = f"{SEC_SUBMISSION_URL}/CIK{cik}.json"

    request = Request(
        url,
        headers={
            "User-Agent": user_agent
        },
    )

    try:
        with urlopen(request, timeout=60) as response:
            data = json.loads(
                response.read().decode("utf-8")
            )

    except HTTPError as error:
        raise RuntimeError(
            f"SEC request failed for CIK {cik}: "
            f"HTTP {error.code}"
        ) from error

    cache_file.write_text(
        json.dumps(data, indent=2),
        encoding="utf-8"
    )

    time.sleep(0.25)

    return data


def enrich_filing(filing, submission):
    raw_sic = submission.get("sic")

    sic = (
        str(raw_sic).zfill(4)
        if raw_sic is not None and str(raw_sic).strip()
        else ""
    )

    business_address = (
        submission.get("addresses", {})
        .get("business", {})
    )

    return{
        **filing,
        "sic": sic,
        "sic_descriptions": submission.get("sicDescription"),
        "state_of_incorporation": submission.get("StateOfIncorporation"),
        "business_country": business_address.get("stateOrCountry"),
        "business_country_description": business_address.get("stateOrCountryDescription"),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Filter and enrich a filing queue"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Number of queue entries to process"
    )

    args = parser.parse_args()

    project_directory = Path(__file__).resolve().parent
    settings = dotenv_values(project_directory / ".env")

    user_agent = settings.get("SEC_IDENTITY")

    if not user_agent:
        raise RuntimeError(
            "SEC_IDENTITY is missing from .env"
        )

    queue_file = (
        project_directory
        / "data"
        / "filing_queue.json"
    )

    filings = json.loads(
        queue_file.read_text(encoding="utf-8")
    )

    cache_directory = (
        project_directory
        / "data"
        / "sec_submissions"
    )
    cache_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    selected_filings = filings[:args.limit]
    eligible_filings = []
    country_skipped_filings = []
    sic_skipped_filings = []
    missing_sic_filings = []

    for number, filing in enumerate(
        selected_filings,
        start=1
    ):
        cik = filing["cik"]

        print(
            f"Checking {number}/{len(selected_filings)}: "
            f"{filing['company_name']}"
        )

        submission = load_submission(
            cik,
            user_agent,
            cache_directory
        )

        enriched_filing = enrich_filing(
            filing,
            submission
        )

        if not enriched_filing["sic"]:
            missing_sic_filings.append(enriched_filing)

            print(
                f"Skipped {filing['company_name']}"
                "(missing SIC"
            )

            continue

        if enriched_filing["sic"] in EXCLUDED_SICS:
            sic_skipped_filings.append(enriched_filing)

            print(
                f"skipped {filing['company_name']}"
                f"(SIC {enriched_filing['sic']})"
            )
            continue

        if enriched_filing["business_country"] not in US_STATE_CODES:
            country_skipped_filings.append(enriched_filing)

            print(
                f"skipped {filing['company_name']}"
                f"(non-U.S. location: "
                f"{enriched_filing['business_country_description']})"
            )

            continue


        eligible_filings.append(enriched_filing)

    output_file = (
        project_directory
        / "data"
        / f"filtered_filing_queue.json"
    )

    output_file.write_text(
        json.dumps(eligible_filings, indent=2),
        encoding="utf-8"
    )

    country_skipped_file = (
        project_directory
        / "data"
        / f"country_review_queue.json"
    )

    country_skipped_file.write_text(
        json.dumps(country_skipped_filings, indent=2),
        encoding="utf-8"
    )

    missing_sic_file = (
        project_directory
        / "data"
        / f"missing_sic_queue.json"
    )

    missing_sic_file.write_text(
        json.dumps(missing_sic_filings, indent=2),
        encoding="utf-8"
    )

    print("\nFinished.")
    print(f"Checked: {len(selected_filings)}")
    print(f"Eligible: {len(eligible_filings)}")
    print(f"SIC-excluded records: {len(sic_skipped_filings)}")
    print(f"Missing SIC records: {len(missing_sic_filings)}")
    print(f"To be review: {len(country_skipped_filings)}")
    print(f"Saved to: {output_file}")


if __name__ == "__main__":
    main()