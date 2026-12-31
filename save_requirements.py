import argparse
import json

from pathlib import Path
from supabase_client import supabase




def find_category_id(name):
    response = (
        supabase
        .table("categories")
        .select("id")
        .ilike("name", name)
        .execute()
    )

    if not response.data:
        return None

    return response.data[0]["id"]


def get_or_create_category(name):
    existing_id = find_category_id(name)

    if existing_id is not None:
        return existing_id

    response = (
        supabase
        .table("categories")
        .insert({
            "name": name,
            "is_root": False
        })
        .execute()
    )

    return response.data[0]["id"]


def save_requirements(parent_name, output_file):
    parent_id = find_category_id(parent_name)

    if parent_id is None:
        raise RuntimeError(
            f"Parent category not found: {parent_name}"
        )

    output_path = Path(output_file)

    with output_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    requirements = data.get("subcategories", [])

    for requirement in requirements:
        child_name = requirement["name"]
        child_id = get_or_create_category(child_name)

        existing_link = (
            supabase
            .table("category_links")
            .select("parent_id")
            .eq("parent_id", parent_id)
            .eq("child_id", child_id)
            .execute()
        )

        if existing_link.data:
            print(f"Already exists: {child_name}")
            continue

        (
            supabase
            .table("category_links")
            .insert({
                "parent_id": parent_id,
                "child_id": child_id,
                "spend": requirement["spend"],
                "reason": requirement["reason"]
            })
            .execute()
        )

        print(f"Saved: {child_name}")


def main():
    parser = argparse.ArgumentParser(
        description="Save generated category requirements to Supabase"
    )

    parser.add_argument(
        "parent_category",
        help="Parent category, such as Robotics"
    )

    parser.add_argument(
        "output_file",
        help="Path to the generated JSON output file"
    )

    args = parser.parse_args()

    save_requirements(
        args.parent_category,
        args.output_file
    )


if __name__ == "__main__":
    main()