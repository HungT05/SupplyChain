import argparse
import re

from datetime import    datetime
from pathlib import Path
from typing import List, Literal

from dotenv import dotenv_values
from google import genai
from pydantic import BaseModel
from supabase_client import supabase

from google.genai import types
from save_requirements import save_requirements

class Subcategory(BaseModel):
    name: str
    spend: Literal["high", "medium", "low"]
    reason: str

class SubcategoryResponse(BaseModel):
    subcategories: List[Subcategory]


settings = dotenv_values(Path(__file__).resolve().parent / ".env")
gemini_api_key = settings.get("GEMINI_API_KEY") or ""

if not gemini_api_key:
    raise RuntimeError("GEMINI_API_KEY is missing from .env")

client = genai.Client(
    api_key=gemini_api_key,
    http_options=types.HttpOptions(timeout=300000)
)

parser = argparse.ArgumentParser(
    description="Generate supply requirement for a category"
)

parser.add_argument(
    "category",
    help="Category to analyze"
)

args = parser.parse_args()
category = args.category

parent_response = (
    supabase
    .table("categories")
    .select("id")
    .ilike("name", category)
    .execute()
)

if not parent_response.data:
    raise RuntimeError(f"Category not found: {category}")

parent_id = parent_response.data[0]["id"]

children_response = (
    supabase
    .table("category_links")
    .select("child_id")
    .eq("parent_id", parent_id)
    .execute()
)

child_ids = {
    link["child_id"]
    for link in (children_response.data or [])
}

categories_response = (
    supabase
    .table("categories")
    .select("id, name, is_root")
    .execute()
)

#existing_categories = [ #Hide the current subcategories
#    row["name"]
#    for row in (categories_response.data or [])
#    if row["id"] not in child_ids or row["is_root"]
#]

existing_categories = [
    row["name"]
    for row in (categories_response.data or [])
]

#existing_children = [ #Show the current subcategories, but tell gemini to not return subcategories on the list
#    row["name"]
#    for row in (categories_response.data or [])
#    if row["id"] in child_ids
#]

prompt = f"""
You are mapping what an industry depends on.

Current parent category: {category}

List 5 to 8 products or technologies that companies in this category
must buy or build and that are among their largest costs or cost drivers.

Do not list:
- Customers
- General costs such as rent, marketing, or office software
- Minor components or incidental tools
- Types of the industry's own finished products

Use short, common names.

Existing categories:
{existing_categories}

Reuse an existing category name whenever it represents the same product,
technology, or requirement. This includes top-level categories such as AI.

Do not create duplicate categories, synonyms, or renamed versions of
existing categories.

An existing category may be linked to multiple parent categories.

For each result, give:
- name
- spend: high, medium, or low
- reason: one sentence explaining why it is a significant cost driver
  or an important required input

Return only the requested JSON structure.
"""

try:
    print("Sending request to Gemini...")

    response = client.interactions.create(
        model="gemini-helium",
        input=prompt,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": SubcategoryResponse.model_json_schema(),
        },
    )

    print("Gemini response received.")

except Exception as error:
    print("Error: Gemini request failed or timed out.")
    print(f"Details: {error}")
    raise SystemExit(1)

output_text = response.output_text or ""

if not output_text:
    raise RuntimeError("Gemini returned no text output")

result = SubcategoryResponse.model_validate_json(output_text)

output_directory = Path("outputs")
output_directory.mkdir(exist_ok=True)

safe_category = re.sub(r"[^a-zA-Z0-9_-]+", "_", category.lower())
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

output_file = output_directory / (
    f"{safe_category}_subcategories_{timestamp}.json"
)
output_file.write_text(
    result.model_dump_json(indent=2),
    encoding="utf-8"
)

print(f"Saved {len(result.subcategories)} subcategories to {output_file}")

try:
    save_requirements(category, output_file)
    print("Save subcategories to Supabase")

except Exception as error:
    print("The JSON file was saved, but the database save failed")
    print(f"Details: {error}")
    raise SystemExit(1)

for subcategory in result.subcategories:
    print(f"- {subcategory.name} ({subcategory.spend})")