import os
import json
import pdfplumber
import pytesseract
import pandas as pd
from openai import OpenAI

# =========================
# CONFIGURATION
# =========================
RESUME_FOLDER = r"C:\Users\HP\Downloads\Sr Manager - Director – Learning & Development Jan 24,2026"
OUTPUT_FILE = "parsed_resumes.xlsx"
OPENAI_API_KEY = "API-KEY-HERE"

client = OpenAI(api_key=OPENAI_API_KEY)

SYSTEM_PROMPT = """
You are an HR resume parser.

Extract the following details from the resume text and return ONLY valid JSON.

Required JSON format:
{
  "name": null,
  "email": null,
  "phone": null,
  "years_of_experience": null,
  "last_designation": null
}

Rules:
- Do not include explanations
- Years of experience must be a number (example: 5 or 4.5)
- Last designation = most recent job title
- If data is missing, keep value as null
"""

# =========================
# PDF TEXT EXTRACTION
# =========================
def extract_text_from_pdf(pdf_path):
    text = ""

    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"

        # OCR fallback for scanned PDFs
        if not text.strip():
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    image = page.to_image(resolution=300).original
                    text += pytesseract.image_to_string(image)

    except Exception as e:
        print(f"Error reading {pdf_path}: {e}")

    return text.strip()

# =========================
# AI PARSING
# =========================
def parse_resume_with_ai(resume_text):
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": resume_text[:12000]}
            ],
            temperature=0
        )

        content = response.choices[0].message.content
        return json.loads(content)

    except Exception as e:
        print("AI parsing error:", e)
        return {
            "name": None,
            "email": None,
            "phone": None,
            "years_of_experience": None,
            "last_designation": None
        }

# =========================
# MAIN PROCESSING
# =========================
def process_all_resumes(folder_path):
    results = []

    for file_name in os.listdir(folder_path):
        if file_name.lower().endswith(".pdf"):
            file_path = os.path.join(folder_path, file_name)
            print(f"Processing: {file_name}")

            resume_text = extract_text_from_pdf(file_path)
            if not resume_text:
                continue

            parsed_data = parse_resume_with_ai(resume_text)
            parsed_data["file_name"] = file_name

            results.append(parsed_data)

    return pd.DataFrame(results)

# =========================
# RUN SCRIPT
# =========================
if __name__ == "__main__":
    df = process_all_resumes(RESUME_FOLDER)
    df.to_excel(OUTPUT_FILE, index=False)
    print(f"\nCompleted. Data saved to {OUTPUT_FILE}")