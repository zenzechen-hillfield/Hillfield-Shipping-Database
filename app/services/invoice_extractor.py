import re


def extract_invoice_fields(text: str) -> dict:
    data = {
        "invoice_number": None,
        "invoice_date": None,
        "total_value": None,
    }

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    # Try to find invoice number by looking for likely invoice patterns
    invoice_patterns = [
        r"\bIN\d{6,}\b",
        r"\bINV[-]?\d+\b",
        r"\b[A-Z]{1,4}\d{6,}\b",
    ]

    for line in lines:
        for pattern in invoice_patterns:
            match = re.search(pattern, line)
            if match:
                data["invoice_number"] = match.group()
                break

        if data["invoice_number"]:
            break

    # Find invoice date
    for line in lines:
        date_match = re.search(
            r"\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{4}",
            line,
        )
        if date_match:
            data["invoice_date"] = date_match.group()
            break

    # Find total value
    for line in lines:
        lower = line.lower()

        if "total" in lower:
            amounts = re.findall(r"\d[\d,]*\.?\d*", line)

            if amounts:
                data["total_value"] = amounts[-1].replace(",", "")

    return {k: v for k, v in data.items() if v is not None}