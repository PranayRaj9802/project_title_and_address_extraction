import time
import json
import os
import pathlib
from google.generativeai import configure, GenerativeModel
from google.api_core.exceptions import ResourceExhausted
from dotenv import load_dotenv

load_dotenv()

# === Hardcoded Gemini API key (move to env var in production) ===
GENAI_API_KEY = os.getenv("GENAI_API_KEY")
configure(api_key=GENAI_API_KEY)

# === Instructional Prompt ===
PROMPT = """
You are an expert at interpreting architectural drawings.

Your job:
    - Extract the *Project Name* (e.g., "ABC High School Renovation", "New Plaza Tower"). Project might be mentioned under project tab or job information tab. Also sometimes it also contains word from address
    - Extract only the *Project Address* (if found) near the project name.
    - Give the full project name, don't exclude anything from it
    - If project name or project info word is mentioned, pick the project name from there.
    - Always include words like addition, alteration, renovation, construction etc. in the project name
    - It might happen that project name only contain words like Major Renovations, in such cases don't include the name of school in project name, rather make it a part of address.
    - If firm name appears right before project name, then include it as well in the project name.
    - Project name and project address are usually present together. If project name is found at multiple places, prioritize getting the project name present near address
    - The address might be as short as city and state. Usually the project address is the shortest of all the addresses mentioned and is present right after the project name. Only get the relevant part. don't include other addresses
    - Project address might not always be present. Don't extract project address from project name. If not explicitly mentioned return blank.
    - Extract exact text and don't add anything of yours
    - Don’t return any firm names, people names, or unrelated addresses
    - Project name and address will usually be present at the right end of the page, if not right, then at any other border. But not at the center of the page
    - If single piece of text contains project name and address, separate them - the address might contain pin code
    - Remove newlines from the names and addresses, replace them with the spaces
    - Also can you tell where is the project name and address located in the pdf only from one of the following:
      locations = [
        'top',
        'right',
        'bottom',
        'left'
      ]
    - I also want you to tell me the page number from which the project name and address have been extracted. Simply return integer for page number, starting from 1. And calculate the page number yourself, from 1. Don't use page number written on the pdf.

Return the best match among both versions. Prioritize:
- Project name next to address
- Exact match (don’t add or modify content)
- Avoid firm names, unrelated addresses

Return a JSON object in the following format:
{
  "project_name": "...",
  "project_address": "...",
  "location": "...",
  "page_number": "..."
}
"""

# # === Function: Call Gemini with PDF ===
# def get_project_name_address_gemini(pdf_path: str, prompt: str = PROMPT, retries: int = 3):
#     p = pathlib.Path(pdf_path)
#     model = GenerativeModel("gemini-2.5-flash")

#     for attempt in range(retries):
#         try:
#             response = model.generate_content(
#                 contents=[
#                     {"mime_type": "application/pdf", "data": p.read_bytes()},
#                     prompt
#                 ],
#                 generation_config={"temperature": 0}  # ✅ use dict instead of class
#             )
#             return response.text
#         except ResourceExhausted as e:
#             print(f"[Gemini] Quota exceeded. Attempt {attempt + 1}/{retries}. Retrying in 25s...")
#             time.sleep(25)

#     raise Exception("[Gemini] Quota limit reached. Please try again later.")

# # === Function: Parse Gemini JSON response ===
# def parse_project_info(gemini_output: str):
#     try:
#         cleaned = gemini_output.strip().strip("```json").strip("```").strip()
#         project_info = json.loads(cleaned)
#         return project_info
#     except json.JSONDecodeError as e:
#         print("[Gemini Parser] Failed to parse JSON:", e)
#         return None


# === Function: Call Gemini with PDF ===
def get_project_name_address_gemini(pdf_path: str, prompt: str = PROMPT, retries: int = 3):
    p = pathlib.Path(pdf_path)
    model = GenerativeModel("gemini-2.5-flash")

    for attempt in range(retries):
        try:
            response = model.generate_content(
                contents=[
                    {"mime_type": "application/pdf", "data": p.read_bytes()},
                    prompt
                ],
                generation_config={"temperature": 0}
            )
            return response.text

        except ResourceExhausted:
            print(f"[Gemini] Quota exceeded. Attempt {attempt + 1}/{retries}. Retrying in 25s...")
            time.sleep(25)

        except Exception as e:
            print(f"[Gemini] Unexpected error on attempt {attempt + 1}: {e}")
            break

    raise Exception("[Gemini] Failed to generate project name/address after retries.")

# === Function: Parse Gemini JSON response ===
def parse_project_info(gemini_output: str):
    try:
        cleaned = gemini_output.strip().strip("```json").strip("```").strip()
        project_info = json.loads(cleaned)

        # Optional: basic validation
        if not isinstance(project_info, dict) or "project_name" not in project_info:
            print("[Gemini Parser] Missing expected fields in output.")
            return None

        return project_info

    except json.JSONDecodeError as e:
        print("[Gemini Parser] Failed to parse JSON:", e)
        return None
    
# === Test block ===
if __name__ == "__main__":
    test_pdf_path = "/home/robince/rfq_ingestion/project_title_and_address_extraction/src/tmp/sample.pdf"
    try:
        output = get_project_name_address_gemini(test_pdf_path)
        parsed = parse_project_info(output)
        print(json.dumps(parsed, indent=2))
    except Exception as e:
        print("[Test] Error:", str(e))
