import argparse

from supabase_client import supabase



def find_category_id(category_name):
    response = (
        supabase
        .table("categories")
        .select("id")
        .ilike("name", category_name)
        .execute()
    )

    if not response.data:
        return None

    return response.data[0]["id"]

def show_categories():
    categories_response = (
        supabase
        .table("categories")
        .select("id, name")
        .order("name")
        .execute()
    )

    links_response = (
        supabase
        .table("category_links")
        .select("child_id")
        .execute()
    )

    child_ids = {
        link["child_id"]
        for link in (links_response.data or [])
    }

    print("Available categories:\n")

    for category in categories_response.data or []:
        if category["id"] not in child_ids:
            print(f"- {category['name']}")


def show_requirements(category_name):
    parent_id = find_category_id(category_name)

    if parent_id is None:
        print(f"Category not found: {category_name}")
        return

    links_response = (
        supabase
        .table("category_links")
        .select("child_id, spend, reason")
        .eq("parent_id", parent_id)
        .execute()
    )

    if not links_response.data:
        print(f"No supply requirements found for {category_name}.")
        return

    print(f"\nSupply requirements for {category_name}:\n")

    for link in links_response.data:
        child_response = (
            supabase
            .table("categories")
            .select("name")
            .eq("id", link["child_id"])
            .execute()
        )

        child_name = child_response.data[0]["name"]

        print(f"- {child_name}")
        print(f"  Spend: {link['spend']}")
        print(f"  Reason: {link['reason']}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Supply Chain command-line program"
    )

    parser.add_argument(
        "category",
        nargs="?",
        help="Category whose supply requirement should be displayed"
    )

    args = parser.parse_args()

    if args.category:
        show_requirements(args.category)
    else:
        show_categories()


if __name__ == "__main__":
    main()