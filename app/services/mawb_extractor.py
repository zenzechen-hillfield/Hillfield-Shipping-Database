import re


def extract_mawb_fields(text: str) -> dict:
    data = {
        "mawb": None,
        "shipper": None,
        "consignee": None,
        "departure_airport": None,
    }

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    # MAWB number, like 112-06740414
    for line in lines:
        match = re.search(r"\b\d{3}-\d{8}\b", line)
        if match:
            data["mawb"] = match.group()
            break

    # Shipper
    for i, line in enumerate(lines):
        if "Shipper's Name and Address" in line:
            for next_line in lines[i + 1:i + 12]:
                if (
                    "CO." in next_line
                    or "LTD" in next_line
                    or "LIMITED" in next_line
                    or "MANUFACTURING" in next_line
                ):
                    data["shipper"] = next_line
                    break

    # Consignee
    for i, line in enumerate(lines):
        if "Consignee's Name and Address" in line:
            for next_line in lines[i + 1:i + 12]:
                if "COMPANY" in next_line:
                    data["consignee"] = next_line.replace("COMPANY", "").strip()
                    break

    # Departure airport
    for i, line in enumerate(lines):
        if "Airport of Departure" in line:
            for next_line in lines[i + 1:i + 12]:
                if "," in next_line and len(next_line) > 5:
                    data["departure_airport"] = next_line
                    break

    return {k: v for k, v in data.items() if v is not None}