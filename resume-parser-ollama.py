import os
import json
import pdfplumber
import pytesseract
import pandas as pd
import requests

# =========================
# CONFIGURATION
# =========================
# RESUME_FOLDER = r"C:\Users\HP\Downloads\Sr Manager - Director – Learning & Development Jan 24,2026"
RESUME_FOLDER = r"C:\Users\safwan\Downloads\resume-parser"
OUTPUT_FILE = "parsed_resumes.xlsx"

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3"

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

def request_ollama(prompt):
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "system": SYSTEM_PROMPT,
        "max_tokens": 1000,
        "temperature": 0.2,
        "top_p": 0.9,
        "n": 1,
        "stop": None
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=3000)
        response.raise_for_status()

        text = response.text.strip()
        try:
            data = json.loads(text)
            raw_output = data.get("response", "").strip()
        except json.JSONDecodeError:
            # Handle newline-delimited JSON (NDJSON) or multiple JSON objects in the response
            raw_output_parts = []
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    if "response" in obj:
                        raw_output_parts.append(obj.get("response", ""))
                    elif "message" in obj and isinstance(obj["message"], str):
                        raw_output_parts.append(obj["message"])
            raw_output = "".join(raw_output_parts).strip()

        return raw_output if raw_output else None

    except Exception as e:
        print(f"Error communicating with Ollama API: {e}")
        return None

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

            parsed_data = request_ollama("\nParse resume\nRESUME TEXT:\n" + resume_text[:2000])
            try:
                parsed_data = json.loads(parsed_data)
            except (json.JSONDecodeError, TypeError):
                parsed_data = {
                    "name": None,
                    "email": None,
                    "phone": None,
                    "years_of_experience": None,
                    "last_designation": None
                }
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