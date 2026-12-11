"""spaCy NLP service for European supply chain query parsing & exception entity extraction."""

from functools import lru_cache
import re
from typing import Any
import spacy

SUPPLY_CHAIN_PATTERNS = [
    # Exact IDs
    {"label": "SHIPMENT_ID", "pattern": [{"TEXT": {"REGEX": r"^SHP-\d{3,5}$"}}]},
    {"label": "SKU_ID", "pattern": [{"TEXT": {"REGEX": r"^SKU-\d{3,5}$"}}]},
    {"label": "EXCEPTION_ID", "pattern": [{"TEXT": {"REGEX": r"^EXC-\d{3,5}$"}}]},
    # European Hubs, Ports & Alpine Corridors
    {"label": "EU_HUB", "pattern": "Rotterdam"},
    {"label": "EU_HUB", "pattern": "Maasvlakte"},
    {"label": "EU_HUB", "pattern": "Antwerp"},
    {"label": "EU_HUB", "pattern": "Antwerp-Bruges"},
    {"label": "EU_HUB", "pattern": "Hamburg"},
    {"label": "EU_HUB", "pattern": "Frankfurt"},
    {"label": "EU_HUB", "pattern": "Lyon"},
    {"label": "EU_HUB", "pattern": "Milan"},
    {"label": "EU_HUB", "pattern": "Madrid"},
    {"label": "EU_HUB", "pattern": "Gdańsk"},
    {"label": "EU_HUB", "pattern": "Gdansk"},
    {"label": "EU_HUB", "pattern": "Basel"},
    {"label": "EU_HUB", "pattern": "Innsbruck"},
    {"label": "EU_HUB", "pattern": "Munich"},
    {"label": "CORRIDOR", "pattern": "Brenner Pass"},
    {"label": "CORRIDOR", "pattern": "Gotthard"},
    {"label": "CORRIDOR", "pattern": "North Sea"},
    {"label": "CORRIDOR", "pattern": "TEN-T"},
    # Cargo Types
    {"label": "CARGO", "pattern": [{"LOWER": "cold"}, {"LOWER": "-"}, {"LOWER": "chain"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "cold"}, {"LOWER": "chain"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "cold-chain"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "biologics"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "pharma"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "inverters"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "ev"}, {"LOWER": "inverters"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "bearings"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "electronics"}]},
    # EU Regulations & Systems
    {"label": "REGULATION", "pattern": [{"LOWER": "eu"}, {"LOWER": "gdp"}]},
    {"label": "REGULATION", "pattern": [{"LOWER": "eu-gdp"}]},
    {"label": "REGULATION", "pattern": [{"LOWER": "eu"}, {"LOWER": "ics2"}]},
    {"label": "REGULATION", "pattern": [{"LOWER": "ics2"}]},
    {"label": "REGULATION", "pattern": [{"LOWER": "tachograph"}]},
    {"label": "REGULATION", "pattern": [{"LOWER": "e-cmr"}]},
    # Carriers
    {"label": "CARRIER", "pattern": "Maersk"},
    {"label": "CARRIER", "pattern": "DHL"},
    {"label": "CARRIER", "pattern": "DB Cargo"},
    {"label": "CARRIER", "pattern": "DB Schenker"},
    {"label": "CARRIER", "pattern": "Lufthansa Cargo"},
    {"label": "CARRIER", "pattern": "Geodis"},
    {"label": "CARRIER", "pattern": "Kuehne+Nagel"},
]

DELAY_LEMMAS = {"delay", "late", "risk", "risky", "slip", "backlog", "queue", "hold", "ban", "snow", "fog", "gale"}
INVENTORY_LEMMAS = {"stockout", "stock", "inventory", "shortage", "reorder", "sku", "supply", "warehouse", "buffer"}
EXCEPTION_LEMMAS = {"exception", "alert", "escalate", "incident", "disruption", "critical"}


@lru_cache(maxsize=1)
def _load_nlp():
    model_name = "en_core_web_sm"
    try:
        nlp = spacy.load(model_name)
    except OSError:
        nlp = spacy.blank("en")
        model_name = "en_blank_fallback"

    if "entity_ruler" not in nlp.pipe_names:
        if "ner" in nlp.pipe_names:
            ruler = nlp.add_pipe("entity_ruler", before="ner")
        else:
            ruler = nlp.add_pipe("entity_ruler")
        ruler.add_patterns(SUPPLY_CHAIN_PATTERNS)

    return nlp, model_name


def get_nlp_metadata() -> dict[str, Any]:
    nlp, model_name = _load_nlp()
    return {
        "modelName": model_name,
        "pipeline": list(nlp.pipe_names),
        "customPatterns": len(SUPPLY_CHAIN_PATTERNS),
    }


def _normalize_hub(text: str) -> str:
    low = text.lower()
    if low == "gdansk":
        return "Gdańsk"
    if low == "maasvlakte":
        return "Rotterdam"
    if low == "antwerp-bruges":
        return "Antwerp"
    return text


def parse_search_query(query: str) -> dict[str, Any]:
    """Run spaCy tokenization, lemmatization & EntityRuler on a Command Bar query."""
    clean = query.strip()
    if not clean:
        return {
            "query": "",
            "intent": "Browse",
            "suggestedTab": None,
            "badges": [],
            "entities": [],
            "searchTokens": [],
            "modelName": get_nlp_metadata()["modelName"],
        }

    nlp, model_name = _load_nlp()
    doc = nlp(clean)

    badges = []
    entities = []
    seen_badges = set()

    def add_badge(b: str):
        if b not in seen_badges:
            seen_badges.add(b)
            badges.append(b)

    has_sku_entity = False
    has_exc_entity = False

    for ent in doc.ents:
        entities.append({"text": ent.text, "label": ent.label_})
        if ent.label_ == "SHIPMENT_ID":
            add_badge(f"Lookup: {ent.text}")
        elif ent.label_ == "SKU_ID":
            has_sku_entity = True
            add_badge(f"SKU: {ent.text}")
        elif ent.label_ == "EXCEPTION_ID":
            has_exc_entity = True
            add_badge(f"Exception: {ent.text}")
        elif ent.label_ == "EU_HUB":
            add_badge(f"Hub: {_normalize_hub(ent.text)}")
        elif ent.label_ == "CORRIDOR":
            add_badge(f"Corridor: {ent.text}")
        elif ent.label_ == "CARGO":
            label = "Cold-Chain" if "cold" in ent.text.lower() or "biologic" in ent.text.lower() else ent.text.title()
            add_badge(f"Cargo: {label}")
        elif ent.label_ == "REGULATION":
            add_badge(f"Compliance: {ent.text.upper()}")
        elif ent.label_ == "GPE":
            add_badge(f"Hub: {ent.text}")

    lemmas = {(t.lemma_ or t.text).lower() for t in doc if not t.is_space}

    is_delay = bool(lemmas & DELAY_LEMMAS)
    is_inventory = bool(lemmas & INVENTORY_LEMMAS) or has_sku_entity
    is_exception = bool(lemmas & EXCEPTION_LEMMAS) or has_exc_entity

    if is_delay:
        add_badge("Intent: Delay / Risk")
    if is_inventory:
        add_badge("Intent: Inventory")
    if is_exception:
        add_badge("Intent: Exception")

    if is_inventory:
        intent = "InventoryLookup"
        suggested_tab = "inventory"
    elif is_exception:
        intent = "ExceptionTriage"
        suggested_tab = "exceptions"
    elif is_delay and not any(e["label"] == "SHIPMENT_ID" for e in entities):
        intent = "RiskFilter"
        suggested_tab = "shipments"
    else:
        intent = "ShipmentSearch"
        suggested_tab = "shipments" if len(clean) >= 3 else None

    search_tokens = [
        (t.lemma_ or t.text).lower()
        for t in doc
        if not t.is_stop and not t.is_punct and not t.is_space
    ]

    return {
        "query": clean,
        "intent": intent,
        "suggestedTab": suggested_tab,
        "badges": badges,
        "entities": entities,
        "searchTokens": search_tokens,
        "modelName": model_name,
    }


def extract_exception_entities(text: str) -> dict[str, Any]:
    """Extract structured European supply-chain badges & severity from incident text."""
    nlp, model_name = _load_nlp()
    doc = nlp(text)

    tags = []
    seen = set()

    def add_tag(tag: str):
        if tag not in seen:
            seen.add(tag)
            tags.append(tag)

    for ent in doc.ents:
        if ent.label_ == "EU_HUB":
            hub_name = _normalize_hub(ent.text)
            prefix = "Port" if hub_name in ("Rotterdam", "Antwerp", "Hamburg", "Gdańsk") else "Hub"
            add_tag(f"{prefix}: {hub_name}")
        elif ent.label_ == "CORRIDOR":
            add_tag(f"Corridor: {ent.text}")
        elif ent.label_ == "CARGO":
            add_tag(f"Cargo: {ent.text.title()}")
        elif ent.label_ == "REGULATION":
            add_tag(f"Compliance: {ent.text.upper()}")
        elif ent.label_ == "CARRIER":
            add_tag(f"Carrier: {ent.text}")
        elif ent.label_ in ("SHIPMENT_ID", "SKU_ID"):
            add_tag(ent.text)

    # Extract temperature & duration patterns
    temp_match = re.search(r"(-?\d+(?:\.\d+)?\s*°\s*[CF])", text)
    if temp_match:
        add_tag(f"Temp: {temp_match.group(1).replace(' ', '')}")

    dur_match = re.search(r"(\+?\d+(?:\.\d+)?\s*(?:h|hrs|hours|d|days))\b", text, re.IGNORECASE)
    if dur_match:
        add_tag(f"Impact: {dur_match.group(1)}")

    low = text.lower()
    if any(w in low for w in ("critical", "ban", "exceed", "hold", "stockout", "freeze", "excursion", "backlog")):
        severity = "Critical"
    else:
        severity = "Warning"

    return {
        "entities": tags[:5] if tags else ["Region: Europe", "Status: Flagged"],
        "severity": severity,
        "modelName": model_name,
    }
