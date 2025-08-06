import os
import re
import ast
import pandas as pd

# === Load and cache city/state data ===
def load_city_state_dataframe():
    filepath = os.path.join(os.path.dirname(__file__), "../data/state_city_names.xlsx")
    df = pd.read_excel(filepath)

    df_clean = df.dropna(subset=["State Name Proper", "State Abbreviation", "City Name"])

    def parse_city_list(cities):
        if isinstance(cities, list):
            return set(map(str.lower, cities))
        elif isinstance(cities, str):
            try:
                evaluated = ast.literal_eval(cities)
                if isinstance(evaluated, list):
                    return set(map(str.lower, evaluated))
            except Exception:
                pass
        return set()

    df_clean["City Name"] = df_clean["City Name"].apply(parse_city_list)

    state_to_abbr = df_clean.set_index("State Name Proper")["State Abbreviation"].to_dict()
    abbr_to_state = df_clean.set_index("State Abbreviation")["State Name Proper"].to_dict()
    state_to_cities = df_clean.set_index("State Name Proper")["City Name"].to_dict()

    return {
        "state_to_abbr": state_to_abbr,
        "abbr_to_state": abbr_to_state,
        "state_to_cities": state_to_cities
    }

CACHE = load_city_state_dataframe()

# === Address Parser Function ===
def parse_address(address: str):
    if not isinstance(address, str) or not address.strip():
        return {"address_line_1": "", "city": "", "state": "", "zip_code": ""}

    original = address.strip()
    lowered = original.lower()

    stopwords = {"the", "at", "of", "in", "on", "to", "and", "a", "an"}
    city_suffixes = {"city", "borough", "county", "township", "village", "town"}

    original_words = re.findall(r'\b\w+\b', original)
    lowered_words = [w.lower() for w in original_words]
    clean_indices = [i for i, w in enumerate(lowered_words) if w not in stopwords]
    filtered_words = [original_words[i] for i in clean_indices]
    lowered_filtered = [lowered_words[i] for i in clean_indices]

    zip_code = ""
    for w in reversed(original_words):
        if re.fullmatch(r'\d{5}', w):
            zip_code = w
            break

    found_state = ""
    state_key = ""
    reversed_filtered = list(reversed(lowered_filtered))

    state_to_abbr = CACHE["state_to_abbr"]
    abbr_to_state = CACHE["abbr_to_state"]
    state_to_cities = CACHE["state_to_cities"]

    for full, abbr in sorted(state_to_abbr.items(), key=lambda x: -len(x[0])):
        full_l = full.lower()
        abbr_l = abbr.lower()

        if abbr_l in reversed_filtered:
            found_state = abbr
            state_key = abbr_to_state[abbr]
            break
        elif full_l in reversed_filtered:
            found_state = full
            state_key = full
            break

    found_city = ""
    drop_indices = set()
    if state_key in state_to_cities:
        for city in sorted(state_to_cities[state_key], key=lambda x: -len(x)):
            city_lower = city.lower()
            for i, w in enumerate(lowered_filtered):
                if w == city_lower:
                    found_city = city.title()
                    if i+1 < len(lowered_filtered) and lowered_filtered[i+1] in city_suffixes:
                        drop_indices.update({i, i+1})
                    elif i-1 >= 0 and lowered_filtered[i-1] in city_suffixes:
                        drop_indices.update({i, i-1})
                    else:
                        drop_indices.add(i)
                    break
            if found_city:
                break

    address_line_words = [
        filtered_words[i] for i in range(len(filtered_words))
        if filtered_words[i] != zip_code and
           filtered_words[i].lower() != found_state.lower() and
           i not in drop_indices
    ]
    address_line_1 = " ".join(address_line_words).strip()

    return {
        "address_line_1": address_line_1,
        "city": found_city,
        "state": found_state,
        "zip_code": zip_code
    }

# === Test Block ===
if __name__ == "__main__":
    sample_address = "4705 5th Avenue, Pittsburgh PA, 15213"
    parsed = parse_address(sample_address)
    print("Parsed Address:")
    print(parsed)
