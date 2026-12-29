"""spaCy NLP service for US retail & e-commerce supply chain query parsing & incident tagging."""

from functools import lru_cache
import re
from typing import Any
import spacy

SUPPLY_CHAIN_PATTERNS = [
    # Exact IDs
    {"label": "SHIPMENT_ID", "pattern": [{"TEXT": {"REGEX": r"^SHP-\d{3,5}$"}}]},
    {"label": "SKU_ID", "pattern": [{"TEXT": {"REGEX": r"^SKU-\d{3,5}$"}}]},
    {"label": "EXCEPTION_ID", "pattern": [{"TEXT": {"REGEX": r"^EXC-\d{3,5}$"}}]},
    # US Fulfillment Hubs & Major Cities
    {"label": "US_HUB", "pattern": "Los Angeles"},
    {"label": "US_HUB", "pattern": "LA"},
    {"label": "US_HUB", "pattern": "Seattle"},
    {"label": "US_HUB", "pattern": "Denver"},
    {"label": "US_HUB", "pattern": "Dallas"},
    {"label": "US_HUB", "pattern": "Chicago"},
    {"label": "US_HUB", "pattern": "Atlanta"},
    {"label": "US_HUB", "pattern": "New York"},
    {"label": "US_HUB", "pattern": "NYC"},
    {"label": "US_HUB", "pattern": "Newark"},
    {"label": "US_HUB", "pattern": "Miami"},
    {"label": "US_HUB", "pattern": "Phoenix"},
    {"label": "US_HUB", "pattern": "Charlotte"},
    {"label": "US_HUB", "pattern": "Richmond"},
    {"label": "US_HUB", "pattern": "Omaha"},
    # US Highways & Corridors
    {"label": "CORRIDOR", "pattern": "I-80"},
    {"label": "CORRIDOR", "pattern": "I-95"},
    {"label": "CORRIDOR", "pattern": "I-10"},
    {"label": "CORRIDOR", "pattern": "I-40"},
    {"label": "CORRIDOR", "pattern": "I-70"},
    {"label": "CORRIDOR", "pattern": "I-20"},
    {"label": "CORRIDOR", "pattern": "I-5"},
    {"label": "CORRIDOR", "pattern": "BNSF"},
    # Retail / E-Commerce Cargo Types
    {"label": "CARGO", "pattern": [{"LOWER": "cold"}, {"LOWER": "-"}, {"LOWER": "chain"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "cold"}, {"LOWER": "chain"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "cold-chain"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "jackets"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "winter"}, {"LOWER": "jackets"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "headphones"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "shoes"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "running"}, {"LOWER": "shoes"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "skincare"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "laptops"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "coffee"}, {"LOWER": "makers"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "electronics"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "apparel"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "chocolate"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "juice"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "chargers"}]},
    {"label": "CARGO", "pattern": [{"LOWER": "mugs"}]},
    # Checks / Delays
    {"label": "CHECK", "pattern": [{"LOWER": "customs"}]},
    {"label": "CHECK", "pattern": [{"LOWER": "roadwork"}]},
    {"label": "CHECK", "pattern": [{"LOWER": "backlog"}]},
    {"label": "CHECK", "pattern": [{"LOWER": "driver"}, {"LOWER": "rest"}]},
    # US Carriers
    {"label": "CARRIER", "pattern": "UPS"},
    {"label": "CARRIER", "pattern": "FedEx"},
    {"label": "CARRIER", "pattern": "Maersk"},
    {"label": "CARRIER", "pattern": "J.B. Hunt"},
    {"label": "CARRIER", "pattern": "XPO"},
    {"label": "CARRIER", "pattern": "Ryder"},
    {"label": "CARRIER", "pattern": "Schneider"},
    {"label": "CARRIER", "pattern": "Delta Cargo"},
]

DELAY_LEMMAS = {"delay", "late", "risk", "risky", "slip", "backlog", "queue", "hold", "snow", "rain", "fog", "traffic", "roadwork", "storm"}
INVENTORY_LEMMAS = {"stockout", "stock", "inventory", "shortage", "reorder", "sku", "supply", "warehouse", "low", "buffer"}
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
    if low == "la":
        return "Los Angeles"
    if low in ("nyc", "newark"):
        return "New York"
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
        elif ent.label_ == "US_HUB":
            add_badge(f"Hub: {_normalize_hub(ent.text)}")
        elif ent.label_ == "CORRIDOR":
            add_badge(f"Highway: {ent.text}")
        elif ent.label_ == "CARGO":
            label = "Cold-Chain" if "cold" in ent.text.lower() else ent.text.title()
            add_badge(f"Cargo: {label}")
        elif ent.label_ == "CHECK":
            add_badge(f"Issue: {ent.text.title()}")
        elif ent.label_ == "CARRIER":
            add_badge(f"Carrier: {ent.text}")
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
    """Extract structured US retail supply-chain badges & severity from incident text."""
    nlp, model_name = _load_nlp()
    doc = nlp(text)

    tags = []
    seen = set()

    def add_tag(tag: str):
        if tag not in seen:
            seen.add(tag)
            tags.append(tag)

    for ent in doc.ents:
        if ent.label_ == "US_HUB":
            hub_name = _normalize_hub(ent.text)
            add_tag(f"Hub: {hub_name}")
        elif ent.label_ == "CORRIDOR":
            add_tag(f"Highway: {ent.text}")
        elif ent.label_ == "CARGO":
            add_tag(f"Cargo: {ent.text.title()}")
        elif ent.label_ == "CHECK":
            add_tag(f"Issue: {ent.text.title()}")
        elif ent.label_ == "CARRIER":
            add_tag(f"Carrier: {ent.text}")
        elif ent.label_ in ("SHIPMENT_ID", "SKU_ID"):
            add_tag(ent.text)

    temp_match = re.search(r"(-?\d+(?:\.\d+)?\s*°\s*[CF])", text)
    if temp_match:
        add_tag(f"Temp: {temp_match.group(1).replace(' ', '')}")

    dur_match = re.search(r"(\+?\d+(?:\.\d+)?\s*(?:h|hrs|hours|d|days))\b", text, re.IGNORECASE)
    if dur_match:
        add_tag(f"Impact: {dur_match.group(1)}")

    low = text.lower()
    if any(w in low for w in ("critical", "closed", "exceed", "hold", "stockout", "freeze", "storm", "backlog", "snow")):
        severity = "Critical"
    else:
        severity = "Warning"

    return {
        "entities": tags[:5] if tags else ["Region: US", "Status: Flagged"],
        "severity": severity,
        "modelName": model_name,
    }
