import re


def extract_packing_fields(text: str) -> dict:
    data = {
        "total_cartons": None,
        "total_quantity": None,
        "gross_weight": None,
        "net_weight": None,
    }

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    for line in lines:
        lower = line.lower()

        if "total" in lower:
            numbers = re.findall(r"\d[\d,]*\.?\d*", line)

            clean_numbers = [
                num.replace(",", "")
                for num in numbers
                if num.lower() != "nan"
            ]

            if len(clean_numbers) >= 1 and data["total_cartons"] is None:
                data["total_cartons"] = clean_numbers[1]

            if len(clean_numbers) >= 2 and data["total_quantity"] is None:
                data["total_quantity"] = clean_numbers[0]

            if len(clean_numbers) >= 3 and data["net_weight"] is None:
                data["net_weight"] = clean_numbers[-2]

            if len(clean_numbers) >= 4 and data["gross_weight"] is None:
                data["gross_weight"] = clean_numbers[-1]

    return {k: v for k, v in data.items() if v is not None}