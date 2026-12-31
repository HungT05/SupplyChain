import argparse
import json
import time

from datetime import datetime
from pathlib import Path
from edgar import Company, set_identity

from dotenv import dotenv_values



def save_status(status_file, status_data):
    status_file.write_text(
        json.dumps(status_data, indent=2),
        encoding="utf-8"
    )


def download_business_section(company_record, output_directory):
    cik = company_record["cik"]

    company = Company(cik)
    ten_k = company.latest_tenk

    if ten_k is None:
        raise RuntimeError(f"No 10-k found for CIK {cik}")

    business_text = str(ten_k.business).strip()

    if not business_text:
        raise RuntimeError(f"Item 1 was empty for CIK {cik}")

    output_file = output_directory / f"{cik}_item1_business.txt"

    output_file.write_text(
        business_text,
        encoding="utf-8"
    )

    return output_file


def main():
    parser = argparse.ArgumentParser(
        description="Download Item 1 Business sections"
    )

    parser.add_argument(
        "--queue-file",
        default="data/filtered_filing_queue.json"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=1
    )

    args = parser.parse_args()

    project_directory = Path(__file__).resolve().parent
    settings = dotenv_values(project_directory / ".env")

    sec_identity = settings.get("SEC_IDENTITY")

    if not sec_identity:
        raise RuntimeError("SEC_IDENTITY is missing from .env")

    set_identity(sec_identity)

    queue_file = Path(args.queue_file)

    if not queue_file.is_absolute():
        queue_file = project_directory / queue_file

    companies = json.loads(
        queue_file.read_text(encoding="utf-8")
    )[:args.limit]

    output_directory = (
        project_directory / "data" /"sec_business"
    )
    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    status_file = (
        project_directory / "data" / "download_status.json"
    )

    if status_file.exists():
        status_data = json.loads(
            status_file.read_text(encoding="utf-8")
        )
    else:
        status_data = {}

    for number, company_record in enumerate(
        companies,
        start=1
    ):
        cik = company_record["cik"]
        name = company_record["company_name"]

        if (
            cik in status_data
            and status_data[cik]["status"] == "downloaded"
        ):
            print(f"Already downloaded: {name}")
            continue

        print(f"Downloading {number}/{len(companies)}: {name}")

        try:
            output_file = download_business_section(
                company_record,
                output_directory
            )

            status_data[cik] = {
                "status": "downloaded",
                "company_name": name,
                "output_file": str(output_file),
                "completed_at": datetime.now().isoformat(
                    timespec="seconds"
                ),
                "error": None
            }

            save_status(status_file, status_data)
            print(f"Saved: {output_file}")

        except Exception as error:
            status_data[cik] = {
                "status": "failed",
                "company_name": name,
                "output_file": None,
                "completed_at": datetime.now().isoformat(
                    timespec="seconds"
                ),
                "error": str(error)
            }

            save_status(status_file, status_data)
            print(f"Failed: {name}")
            print(f"Error: {error}")

        time.sleep(0.25)


if __name__ == "__main__":
    main()