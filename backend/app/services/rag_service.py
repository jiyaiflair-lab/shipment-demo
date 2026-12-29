"""Multi-provider RAG service (NVIDIA -> Gemini -> Mistral -> OpenAI -> Local Fallback)."""

from datetime import datetime
from collections import OrderedDict
import json
import re
import time
from typing import Any, Optional
import unicodedata
import httpx
from sqlalchemy.orm import Session

from ..config import settings
from ..database import is_sqlite
from ..models import (
    CopilotSession,
    ExceptionRecord,
    InventoryItem,
    KnowledgeDocument,
    Shipment,
)
from .http_client import get_http_client
from .nlp_service import parse_search_query

# In-memory Optimization #1 (Query Embedding Cache) & #2 (DB-Versioned Response Cache)
_QUERY_EMBED_CACHE: OrderedDict[str, list[float]] = OrderedDict()
_RESPONSE_CACHE: OrderedDict[tuple[Any, ...], tuple[float, dict[str, Any]]] = OrderedDict()
_DB_VERSION: int = 1
_MAX_EMBED_CACHE = 128
_MAX_RESP_CACHE = 64
_RESP_TTL_SECS = 180.0

# Skip quota-exhausted / unauthorized providers for 10m and cache the fastest working models
_PROVIDER_COOLDOWN: dict[str, float] = {}
_COOLDOWN_SECS = 600.0
_WORKING_GEMINI_MODEL: Optional[str] = None
_WORKING_NVIDIA_MODEL: Optional[str] = None


def _is_in_cooldown(provider: str) -> bool:
    until = _PROVIDER_COOLDOWN.get(provider)
    if until is None:
        return False
    if time.monotonic() >= until:
        _PROVIDER_COOLDOWN.pop(provider, None)
        return False
    return True


def _mark_cooldown_if_quota_or_auth(provider: str, exc: Exception) -> None:
    if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (401, 402, 403, 429):
        _PROVIDER_COOLDOWN[provider] = time.monotonic() + _COOLDOWN_SECS


def invalidate_rag_cache() -> int:
    """Bump DB version and clear cached Copilot answers after any Postgres mutation."""
    global _DB_VERSION
    _DB_VERSION += 1
    _RESPONSE_CACHE.clear()
    return _DB_VERSION


def _get_cached_query_embedding(query: str) -> Optional[list[float]]:
    key = query.strip().lower()
    vec = _QUERY_EMBED_CACHE.get(key)
    if vec is not None:
        _QUERY_EMBED_CACHE.move_to_end(key)
    return vec


def _set_cached_query_embedding(query: str, vec: list[float]) -> None:
    key = query.strip().lower()
    _QUERY_EMBED_CACHE[key] = vec
    _QUERY_EMBED_CACHE.move_to_end(key)
    if len(_QUERY_EMBED_CACHE) > _MAX_EMBED_CACHE:
        _QUERY_EMBED_CACHE.popitem(last=False)


def _clean_key(raw: str) -> str:
    return (raw or "").strip().strip('"').strip("'").strip()


def _configured_providers() -> dict[str, bool]:
    return {
        "nvidia": bool(_clean_key(settings.nvidia_api_key)),
        "gemini": bool(_clean_key(settings.gemini_api_key)),
        "mistral": bool(_clean_key(settings.mistral_api_key)),
        "openai": bool(_clean_key(settings.openai_api_key)),
    }


def _any_llm_ready() -> bool:
    p = _configured_providers()
    return p["nvidia"] or p["gemini"] or p["mistral"] or p["openai"]


def _short_error(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        detail = ""
        try:
            body = exc.response.json()
            msg = (
                body.get("error", {}).get("message")
                if isinstance(body.get("error"), dict)
                else body.get("message")
            )
            if msg:
                detail = f" ({str(msg)[:90]})"
        except Exception:
            pass
        return f"HTTP {exc.response.status_code}{detail}"
    return type(exc).__name__


def _embed_with_openai(texts: list[str]) -> list[list[float]]:
    api_key = _clean_key(settings.openai_api_key)
    resp = get_http_client().post(
        "https://api.openai.com/v1/embeddings",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": "text-embedding-3-small", "input": texts},
        timeout=10.0,
    )
    resp.raise_for_status()
    data = sorted(resp.json()["data"], key=lambda item: item["index"])
    return [item["embedding"] for item in data]


def _embed_with_gemini(texts: list[str]) -> list[list[float]]:
    api_key = _clean_key(settings.gemini_api_key)
    client = get_http_client()
    vectors = []
    for text in texts:
        resp = client.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent",
            headers={"x-goog-api-key": api_key},
            json={
                "model": "models/gemini-embedding-001",
                "content": {"parts": [{"text": text}]},
                "outputDimensionality": 1536,
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        vectors.append(resp.json()["embedding"]["values"])
    return vectors


def _embed_texts(texts: list[str]) -> tuple[list[list[float]], str]:
    """Try Gemini 1536-d embeddings first (unless cooled down), then OpenAI embeddings."""
    providers = _configured_providers()
    errors = []

    if providers["gemini"] and not _is_in_cooldown("gemini_embed"):
        try:
            return _embed_with_gemini(texts), "gemini"
        except Exception as exc:
            _mark_cooldown_if_quota_or_auth("gemini_embed", exc)
            msg = _short_error(exc)
            errors.append(f"Gemini: {msg}")
            print(f"[RAG Gemini Embed Error] {msg}")

    if providers["openai"] and not _is_in_cooldown("openai_embed"):
        try:
            return _embed_with_openai(texts), "openai"
        except Exception as exc:
            _mark_cooldown_if_quota_or_auth("openai_embed", exc)
            msg = _short_error(exc)
            errors.append(f"OpenAI: {msg}")
            print(f"[RAG OpenAI Embed Error] {msg}")

    raise RuntimeError("; ".join(errors) or "No active embedding provider available")


def _chat_nvidia(system_prompt: str, human_prompt: str) -> str:
    global _WORKING_NVIDIA_MODEL
    api_key = _clean_key(settings.nvidia_api_key)
    client = get_http_client()
    configured_model = (settings.nvidia_model or "").strip() or "nvidia/nemotron-3.5-lightning-30b-a3b"
    candidates_list = []
    for m in (
        _WORKING_NVIDIA_MODEL,
        configured_model,
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "google/gemma-3-12b-it",
        "nvidia/nemotron-3.5-bolt-e4b",
    ):
        if m and m not in candidates_list:
            candidates_list.append(m)

    last_exc = None
    for model_name in candidates_list:
        for attempt_cfg in (
            {"json_mode": True, "no_think": True},
            {"json_mode": False, "no_think": True},
            {"json_mode": False, "no_think": False},
        ):
            payload: dict[str, Any] = {
                "model": model_name,
                "temperature": 0.2,
                "max_tokens": 300,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": human_prompt},
                ],
            }
            if attempt_cfg["json_mode"]:
                payload["response_format"] = {"type": "json_object"}
            if attempt_cfg["no_think"]:
                payload["chat_template_kwargs"] = {"enable_thinking": False}
            try:
                resp = client.post(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json=payload,
                    timeout=httpx.Timeout(25.0, connect=8.0),
                )
                resp.raise_for_status()
                content = (resp.json()["choices"][0]["message"].get("content") or "").strip()
                if not content:
                    raise ValueError(f"Empty content from {model_name}")
                _WORKING_NVIDIA_MODEL = model_name
                return content
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                if exc.response.status_code == 400:
                    continue
                if exc.response.status_code in (404, 410, 503):
                    break
                raise
            except ValueError as exc:
                last_exc = exc
                continue
    raise last_exc


def _chat_openai(system_prompt: str, human_prompt: str) -> str:
    api_key = _clean_key(settings.openai_api_key)
    resp = get_http_client().post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": "gpt-4o-mini",
            "temperature": 0.2,
            "max_tokens": 220,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": human_prompt},
            ],
        },
        timeout=18.0,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def _chat_gemini(system_prompt: str, human_prompt: str) -> str:
    global _WORKING_GEMINI_MODEL
    api_key = _clean_key(settings.gemini_api_key)
    client = get_http_client()
    candidates_list = [
        "gemini-2.0-flash",
        "gemini-2.5-flash",
        "gemini-flash-latest",
        "gemini-3-flash-preview",
    ]
    if _WORKING_GEMINI_MODEL:
        candidates_list = [_WORKING_GEMINI_MODEL] + [
            m for m in candidates_list if m != _WORKING_GEMINI_MODEL
        ]

    last_exc = None
    for model_name in candidates_list:
        for use_thinking_zero in (True, False):
            gen_cfg: dict[str, Any] = {
                "temperature": 0.2,
                "maxOutputTokens": 220,
                "responseMimeType": "application/json",
            }
            if use_thinking_zero:
                gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
            try:
                resp = client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent",
                    headers={"x-goog-api-key": api_key},
                    json={
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "contents": [{"role": "user", "parts": [{"text": human_prompt}]}],
                        "generationConfig": gen_cfg,
                    },
                    timeout=httpx.Timeout(30.0, connect=8.0),
                )
                resp.raise_for_status()
                _WORKING_GEMINI_MODEL = model_name
                candidates = resp.json().get("candidates", [])
                return candidates[0]["content"]["parts"][0]["text"].strip()
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                if exc.response.status_code == 400 and use_thinking_zero:
                    continue
                if exc.response.status_code in (404, 400, 503):
                    break
                raise
    raise last_exc


def _chat_mistral(system_prompt: str, human_prompt: str) -> str:
    api_key = _clean_key(settings.mistral_api_key)
    resp = get_http_client().post(
        "https://api.mistral.ai/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": "mistral-small-latest",
            "temperature": 0.2,
            "max_tokens": 220,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": human_prompt},
            ],
        },
        timeout=18.0,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def ingest_knowledge_embeddings(db: Session, force: bool = False) -> dict[str, Any]:
    """Generate 1536-d embeddings for KnowledgeDocument rows and save to pgvector."""
    docs = db.query(KnowledgeDocument).all()
    providers = _configured_providers()
    if not (providers["openai"] or providers["gemini"]):
        return {
            "embedded": 0,
            "totalDocs": len(docs),
            "mode": "local-fallback",
            "detail": "Neither OPENAI_API_KEY nor GEMINI_API_KEY configured for embeddings.",
        }

    to_embed = [d for d in docs if force or d.embedding is None]
    if not to_embed:
        return {
            "embedded": 0,
            "totalDocs": len(docs),
            "mode": "pgvector-ready",
            "detail": "All knowledge documents already have embeddings.",
        }

    texts = [f"{d.id} | {d.title}\n{d.excerpt}" for d in to_embed]
    try:
        vectors, used_provider = _embed_texts(texts)
    except Exception as exc:
        return {
            "embedded": 0,
            "totalDocs": len(docs),
            "mode": "local-fallback",
            "detail": f"Embedding failed ({exc}); using PostgreSQL keyword retrieval.",
        }

    for doc, vec in zip(to_embed, vectors):
        doc.embedding = vec
    db.commit()

    return {
        "embedded": len(to_embed),
        "totalDocs": len(docs),
        "mode": f"{used_provider}-pgvector",
        "detail": f"Embedded {len(to_embed)} SOP documents into pgvector using {used_provider}.",
    }


def get_copilot_status(db: Session) -> dict[str, Any]:
    docs = db.query(KnowledgeDocument).all()
    embedded = sum(1 for d in docs if d.embedding is not None)
    providers = _configured_providers()

    if providers["nvidia"]:
        active_mode = "nvidia-rag"
        model = f"{_WORKING_NVIDIA_MODEL or settings.nvidia_model} (fallback: Gemini → Mistral → OpenAI)"
    elif providers["gemini"]:
        active_mode = "gemini-rag"
        model = "gemini-2.5-flash (fallback: Mistral → OpenAI)"
    elif providers["mistral"]:
        active_mode = "mistral-rag"
        model = "mistral-small-latest (fallback: OpenAI)"
    elif providers["openai"]:
        active_mode = "openai-pgvector"
        model = "gpt-4o-mini"
    else:
        active_mode = "local-rag-fallback"
        model = "live-postgres-rag"

    return {
        "openaiConfigured": providers["openai"],
        "providers": providers,
        "pgvectorEnabled": not is_sqlite,
        "docsCount": len(docs),
        "embeddedCount": embedded,
        "mode": active_mode,
        "model": model,
    }


def retrieve_knowledge(db: Session, query: str, top_k: int = 3) -> list[KnowledgeDocument]:
    """Retrieve top matching SOP documents via pgvector cosine distance or token scoring."""
    docs = db.query(KnowledgeDocument).all()
    if not docs:
        return []

    providers = _configured_providers()
    if (providers["openai"] or providers["gemini"]) and not is_sqlite:
        try:
            if any(d.embedding is None for d in docs):
                ingest_knowledge_embeddings(db, force=False)

            if any(d.embedding is not None for d in docs):
                q_vec = _get_cached_query_embedding(query)
                if q_vec is None:
                    q_vec = _embed_texts([query])[0][0]
                    _set_cached_query_embedding(query, q_vec)
                return (
                    db.query(KnowledgeDocument)
                    .filter(KnowledgeDocument.embedding.isnot(None))
                    .order_by(KnowledgeDocument.embedding.cosine_distance(q_vec))
                    .limit(top_k)
                    .all()
                )
        except Exception as exc:
            print(f"[RAG Vector Retrieval Fallback] {exc}")

    stop = {"us", "sop", "guide", "the", "and", "for", "with", "what", "which", "how", "why", "give", "today", "s"}
    tokens = set(re.findall(r"[a-z0-9\-]+", query.lower())) - stop
    synonyms = {
        "4092": {"weather", "i-80", "i-70", "denver", "chicago", "snow", "jackets"},
        "4108": {"port", "los", "angeles", "seattle", "customs", "bnsf", "rail", "inc-us-194", "headphones"},
        "402": {"restock", "chicago", "headphones", "reorder", "stockout"},
        "cold": {"sla", "chilled", "juice", "chocolate", "denver"},
        "snow": {"weather", "i-80", "i-70", "detour"},
        "port": {"port", "los", "angeles", "backlog", "bnsf", "inc-us-194"},
        "traffic": {"highway", "i-95", "charlotte", "driver"},
        "rain": {"highway", "i-95", "charlotte", "driver"},
        "october": {"inc-us-194"},
        "inventory": {"restock", "stockout", "reorder"},
        "plan": {"weather", "port", "restock", "inc-us-194"},
    }
    expanded = set(tokens)
    for tok in tokens:
        expanded |= synonyms.get(tok, set())

    scored = []
    for doc in docs:
        hay = set(re.findall(r"[a-z0-9\-]+", f"{doc.id} {doc.title} {doc.excerpt}".lower())) - stop
        overlap = len(expanded & hay)
        scored.append((overlap, doc))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [doc for _, doc in scored[:top_k]]


def _build_live_ops_context(db: Session) -> dict[str, Any]:
    shipments = db.query(Shipment).all()
    inventory = db.query(InventoryItem).all()
    exceptions = db.query(ExceptionRecord).all()

    return {
        "shipments": [
            {
                "id": s.id,
                "cargo": s.cargo,
                "corridor": f"{s.origin} -> {s.destination}",
                "mode": s.mode,
                "status": s.status,
                "riskScore": s.risk_score,
                "plannedEta": s.planned_eta,
                "predictedEta": s.predicted_eta,
                "delayHours": s.delay_hours,
                "weatherSignal": s.weather_signal,
                "drivers": [
                    f"{d.get('factor')} (+{d.get('impact')}%)"
                    for d in (s.risk_drivers or [])[:2]
                ],
                "summary": s.ai_summary,
            }
            for s in shipments
        ],
        "inventory": [
            {
                "sku": i.sku,
                "name": i.name,
                "warehouse": i.warehouse,
                "status": "PO Drafted" if i.po_drafted else i.status,
                "currentStock": i.current_stock,
                "safetyStock": i.safety_stock,
                "stockoutInDays": i.stockout_in_days,
                "recommendedReorder": i.recommended_reorder,
                "supplier": i.supplier,
                "poDrafted": i.po_drafted,
            }
            for i in inventory
        ],
        "exceptions": [
            {
                "id": e.id,
                "shipmentId": e.shipment_id,
                "title": e.title,
                "severity": e.severity,
                "status": e.status,
                "escalated": e.escalated,
            }
            for e in exceptions
        ],
    }


def _pick_suggested_action(question: str, ops: dict[str, Any]) -> Optional[dict[str, str]]:
    q = question.lower()
    if "4092" in q or "i-80" in q or "denver" in q or "jacket" in q or "snow" in q:
        shp = next((s for s in ops["shipments"] if s["id"] == "SHP-4092"), None)
        if shp and shp["status"] != "Mitigated":
            return {"label": "Simulate SHP-4092 Reroute", "tab": "risk", "shipmentId": "SHP-4092"}
    if "402" in q or "inventory" in q or "stock" in q or "reorder" in q or "sku" in q or "headphone" in q:
        return {"label": "Open Inventory & Forecast", "tab": "inventory"}
    if "exception" in q or "escalat" in q or "chat" in q:
        return {"label": "Review Exceptions & Escalate", "tab": "exceptions"}
    if "4108" in q or "los angeles" in q or "seattle" in q or "port" in q:
        shp = next((s for s in ops["shipments"] if s["id"] == "SHP-4108"), None)
        if shp and shp["status"] != "Mitigated":
            return {"label": "Simulate SHP-4108 Rail Switch", "tab": "risk", "shipmentId": "SHP-4108"}
    return {"label": "Open Risk Intelligence", "tab": "risk"}


def _unavailable_response(
    errors: list[str],
    fallback_reason: Optional[str] = None,
) -> dict[str, Any]:
    """Flag clear service unavailability instead of returning generic DB fallback data."""
    details = errors or ([fallback_reason] if fallback_reason else ["No LLM provider configured."])
    bullet_lines = "\n".join(f"• {d}" for d in details)
    return {
        "answer": (
            "AI Copilot is currently unavailable — no configured LLM provider could respond:\n"
            f"{bullet_lines}\n"
            "Check your API quota/network and retry."
        ),
        "citations": [],
        "suggestedAction": None,
        "mode": "llm-unavailable",
        "fallbackReason": " · ".join(details),
    }


_SMALL_TALK = {
    "hi", "hello", "hey", "hii", "thanks", "thank you", "ok", "okay", "bye",
}


def _ascii_fold(text: str) -> str:
    """Fold accents so search matches regardless of diacritics."""
    return (
        unicodedata.normalize("NFKD", text or "")
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )


def _build_compact_context(
    ops: dict[str, Any],
    question: str,
    context_hint: str = "",
) -> dict[str, Any]:
    """Build compact PostgreSQL context without hiding matching or fleet-wide shipments."""
    q_only = _ascii_fold(question)
    hint_fold = _ascii_fold(context_hint)

    q_shps = {f"shp-{num}" for num in re.findall(r"\b(?:shp-)?(4\d{3})\b", q_only)}
    q_skus = set(re.findall(r"\bsku-\d+\b", q_only))
    q_excs = set(re.findall(r"\bexc-\d+\b", q_only))
    has_q_id = bool(q_shps or q_skus or q_excs)

    is_broad_fleet = any(
        w in q_only
        for w in (
            "all",
            "list",
            "show",
            "how many",
            "count",
            "shipments",
            "delivered",
            "in transit",
            "mitigated",
            "delayed",
            "at risk",
            "summary",
            "overview",
            "brief",
            "status",
            "which",
        )
    )

    # Only carry forward pinned IDs from previous turns for narrow follow-ups ("it", "that")
    if has_q_id:
        explicit_shps, explicit_skus, explicit_excs = q_shps, q_skus, q_excs
    elif not is_broad_fleet and any(p in q_only for p in (" it", "that", "this", "why", "next", "mitigat")):
        explicit_shps = set(re.findall(r"\bshp-\d+\b", hint_fold))
        explicit_skus = set(re.findall(r"\bsku-\d+\b", hint_fold))
        explicit_excs = set(re.findall(r"\bexc-\d+\b", hint_fold))
    else:
        explicit_shps, explicit_skus, explicit_excs = set(), set(), set()

    has_explicit_id = bool(explicit_shps or explicit_skus or explicit_excs)

    def _compact_shp(s: dict[str, Any], detailed: bool = True) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "id": s["id"],
            "cargo": s["cargo"],
            "corridor": s["corridor"],
            "mode": s["mode"],
            "status": s["status"],
            "risk": s["riskScore"],
            "eta": s["predictedEta"],
        }
        if detailed:
            entry["drivers"] = s["drivers"]
            entry["weather"] = s["weatherSignal"]
            entry["summary"] = s["summary"]
        return entry

    if has_explicit_id:
        matched_shps = [
            _compact_shp(s, detailed=True)
            for s in ops["shipments"]
            if s["id"].lower() in explicit_shps
        ]
        matched_inv = [
            {
                "sku": i["sku"],
                "name": i["name"],
                "dc": i["warehouse"],
                "status": i["status"],
                "stock": i["currentStock"],
                "safety": i["safetyStock"],
                "dos": i["stockoutInDays"],
                "recPo": i["recommendedReorder"],
            }
            for i in ops["inventory"]
            if i["sku"].lower() in explicit_skus
        ]
        open_excs = [
            {"id": e["id"], "ref": e["shipmentId"], "title": e["title"], "sev": e["severity"], "status": e["status"]}
            for e in ops["exceptions"]
            if e["id"].lower() in explicit_excs
            or e["shipmentId"].lower() in (explicit_shps | explicit_skus)
        ]
        return {
            "shipments": matched_shps,
            "inventory": matched_inv,
            "openExceptions": open_excs[:4],
        }

    stop_words = {"the", "and", "for", "are", "all", "what", "which", "show", "list", "from", "with", "that", "this", "have", "shipments", "shipment"}
    tokens = {t for t in re.findall(r"[a-z0-9\-]+", q_only) if len(t) >= 3 and t not in stop_words}

    def matches(text: str) -> bool:
        low = _ascii_fold(text)
        return any(tok in low for tok in tokens)

    matched_shps = [
        _compact_shp(s, detailed=True)
        for s in ops["shipments"]
        if tokens and matches(f"{s['id']} {s['cargo']} {s['corridor']} {s['mode']} {s['status']}")
    ]
    if not matched_shps or is_broad_fleet:
        seen_ids = {s["id"] for s in matched_shps}
        for s in ops["shipments"]:
            if s["id"] not in seen_ids:
                # Include compact 1-line records for the remaining fleet so LLM never misses any DB row
                matched_shps.append(_compact_shp(s, detailed=(s["status"] in ("At Risk", "Delayed"))))

    include_inv = is_broad_fleet or any(
        w in q_only for w in ("sku", "stock", "inventory", "reorder", "demand", "forecast", "plan", "summary", "brief", "today", "all")
    )
    matched_inv = (
        [
            {
                "sku": i["sku"],
                "name": i["name"],
                "dc": i["warehouse"],
                "status": i["status"],
                "stock": i["currentStock"],
                "safety": i["safetyStock"],
                "dos": i["stockoutInDays"],
                "recPo": i["recommendedReorder"],
            }
            for i in ops["inventory"]
            if not tokens
            or is_broad_fleet
            or matches(f"{i['sku']} {i['name']} {i['warehouse']} {i['status']}")
            or i["status"] == "Stockout Risk"
        ]
        if include_inv
        else []
    )

    open_excs = [
        {"id": e["id"], "ref": e["shipmentId"], "title": e["title"], "sev": e["severity"], "status": e["status"]}
        for e in ops["exceptions"]
        if not tokens
        or is_broad_fleet
        or matches(f"{e['id']} {e['shipmentId']} {e['title']} {e['status']}")
    ]

    return {
        "shipments": matched_shps[:25],
        "inventory": matched_inv[:8],
        "openExceptions": open_excs[:8],
    }


def _format_pipe_context(compact_ctx: dict[str, Any]) -> str:
    """Optimization #4: Pipe-delimited lines avoid JSON punctuation overhead."""
    lines = []
    for s in compact_ctx.get("shipments", []):
        row = f"SHP|{s['id']}|{s.get('cargo', '')}|{s['corridor']}|{s.get('mode', '')}|{s['status']}|risk:{s['risk']}|ETA:{s['eta']}"
        if s.get("drivers"):
            row += f"|drivers:{', '.join(s['drivers'])}"
        if s.get("weather"):
            row += f"|weather:{s['weather']}"
        if s.get("summary"):
            row += f"|{s['summary']}"
        lines.append(row)
    for i in compact_ctx.get("inventory", []):
        lines.append(
            f"INV|{i['sku']}|{i.get('name', '')}|{i['dc']}|{i['status']}|stock:{i['stock']}/{i['safety']}|DoS:{i['dos']}d|recPO:{i['recPo']}"
        )
    for e in compact_ctx.get("openExceptions", []):
        lines.append(f"EXC|{e['id']}|{e['ref']}|{e['sev']}|{e.get('status', 'Open')}|{e['title']}")
    return "\n".join(lines) or "No matching active alerts."


def _merge_pinned(existing: list[str], new_items: list[str], limit: int = 3) -> list[str]:
    """Keep most recently discussed entities first, deduplicated and capped."""
    merged = []
    for item in new_items + list(existing or []):
        if item and item not in merged:
            merged.append(item)
    return merged[:limit]


def _get_or_create_session(db: Session, session_id: str) -> CopilotSession:
    sid = (session_id or "default-us-ops").strip()[:80] or "default-us-ops"
    sess = db.query(CopilotSession).filter(CopilotSession.session_id == sid).first()
    if not sess:
        sess = CopilotSession(
            session_id=sid,
            pinned_shipments=[],
            pinned_skus=[],
            pinned_hubs=[],
            pinned_topic=None,
            recent_messages=[],
        )
        db.add(sess)
        db.commit()
        db.refresh(sess)
    return sess


def _format_pinned_focus(sess: CopilotSession) -> Optional[str]:
    parts = []
    if sess.pinned_shipments:
        parts.append(", ".join(sess.pinned_shipments))
    if sess.pinned_skus:
        parts.append(", ".join(sess.pinned_skus))
    if sess.pinned_hubs:
        parts.append(", ".join(sess.pinned_hubs))
    if sess.pinned_topic:
        parts.append(sess.pinned_topic)
    return " · ".join(parts) if parts else None


def _update_session_pins_from_text(sess: CopilotSession, text: str) -> None:
    """Use spaCy NLP + regex locally (0 LLM tokens) to pin active entities."""
    parsed = parse_search_query(text)
    shps = re.findall(r"\bSHP-\d{3,5}\b", text.upper())
    skus = re.findall(r"\bSKU-\d{3,5}\b", text.upper())
    hubs = [
        b.replace("Hub: ", "", 1)
        for b in parsed.get("badges", [])
        if b.startswith("Hub: ")
    ]

    if shps:
        sess.pinned_shipments = _merge_pinned(sess.pinned_shipments, shps, limit=3)
    if skus:
        sess.pinned_skus = _merge_pinned(sess.pinned_skus, skus, limit=3)
    if hubs:
        sess.pinned_hubs = _merge_pinned(sess.pinned_hubs, hubs, limit=3)

    intent = parsed.get("intent")
    if intent == "InventoryLookup":
        sess.pinned_topic = "Inventory / Reorder"
    elif intent == "RiskFilter":
        sess.pinned_topic = "Delay / Risk"
    elif intent == "ExceptionTriage":
        sess.pinned_topic = "Exceptions"


def _persist_exchange(
    db: Session,
    sess: CopilotSession,
    question: str,
    result: dict[str, Any],
) -> dict[str, Any]:
    """Update pinned focus from answer and store compact UI transcript in Postgres."""
    _update_session_pins_from_text(sess, result.get("answer", ""))
    focus_str = _format_pinned_focus(sess)

    history = list(sess.recent_messages or [])
    history.append({"role": "user", "text": question})
    history.append(
        {
            "role": "assistant",
            "text": result.get("answer", ""),
            "citations": result.get("citations", []),
            "suggestedAction": result.get("suggestedAction"),
            "mode": result.get("mode"),
            "fallbackReason": result.get("fallbackReason"),
        }
    )
    sess.recent_messages = history[-12:]
    sess.updated_at = datetime.utcnow()
    db.commit()

    return {**result, "pinnedFocus": focus_str}


def get_copilot_session(db: Session, session_id: str) -> dict[str, Any]:
    sess = _get_or_create_session(db, session_id)
    return {
        "sessionId": sess.session_id,
        "pinnedFocus": _format_pinned_focus(sess),
        "recentMessages": list(sess.recent_messages or []),
    }


def clear_copilot_session(db: Session, session_id: str) -> dict[str, Any]:
    sess = _get_or_create_session(db, session_id)
    sess.pinned_shipments = []
    sess.pinned_skus = []
    sess.pinned_hubs = []
    sess.pinned_topic = None
    sess.recent_messages = []
    sess.updated_at = datetime.utcnow()
    db.commit()
    return {"sessionId": sess.session_id, "pinnedFocus": None, "recentMessages": []}


def answer_copilot_query(
    db: Session,
    question: str,
    history: Optional[list[dict[str, str]]] = None,
    session_id: str = "default-us-ops",
) -> dict[str, Any]:
    """Answer via spaCy Pinned Focus + 2-Turn History -> Cache -> OpenAI -> Gemini -> Mistral -> DB."""
    sess = _get_or_create_session(db, session_id)
    clean_q = re.sub(r"[^\w\s]", "", question.strip().lower())
    if clean_q in _SMALL_TALK:
        return {
            "answer": "Hi! Ask me about any US shipment (e.g. SHP-4092), low-stock SKU, or playbook.",
            "citations": [],
            "suggestedAction": None,
            "mode": "instant-0-tokens",
            "fallbackReason": None,
            "pinnedFocus": _format_pinned_focus(sess),
        }

    # Pin any new entities mentioned in this question using local spaCy (0 LLM tokens)
    _update_session_pins_from_text(sess, question)
    pinned_focus = _format_pinned_focus(sess)
    pinned_hint = " ".join(
        list(sess.pinned_shipments or [])
        + list(sess.pinned_skus or [])
        + list(sess.pinned_hubs or [])
    )

    recent_turns = [
        t for t in (history or [])[-4:] if t.get("text") and t.get("role") in ("user", "assistant")
    ]
    if not recent_turns and sess.recent_messages:
        recent_turns = [
            {"role": m["role"], "text": m["text"]}
            for m in sess.recent_messages[-4:]
            if m.get("text") and m.get("role") in ("user", "assistant")
        ]

    combined_hint = f"{pinned_hint} {' '.join(t['text'][:160] for t in recent_turns)}".strip()
    history_sig = f"{pinned_focus or ''}|" + "|".join(
        f"{t['role']}:{t['text'][:60]}" for t in recent_turns
    )

    # Optimization #2: DB-versioned response cache lookup
    cache_key = (" ".join(clean_q.split()), _DB_VERSION, history_sig)
    cached = _RESPONSE_CACHE.get(cache_key)
    if cached is not None:
        ts, cached_res = cached
        if (time.monotonic() - ts) <= _RESP_TTL_SECS:
            _RESPONSE_CACHE.move_to_end(cache_key)
            return _persist_exchange(db, sess, question, {**cached_res, "mode": "cached-0-tokens"})
        _RESPONSE_CACHE.pop(cache_key, None)

    is_broad = any(k in clean_q for k in ("plan", "summary", "overview", "today", "brief", "all"))
    retrieved_docs = retrieve_knowledge(db, f"{question} {combined_hint}".strip(), top_k=3 if is_broad else 2)
    ops_context = _build_live_ops_context(db)
    compact_ctx = _build_compact_context(ops_context, question, context_hint=combined_hint)

    if not _any_llm_ready():
        return {
            **_unavailable_response([], fallback_reason="No LLM API keys configured in backend/.env"),
            "pinnedFocus": pinned_focus,
        }

    sop_block = "\n".join(f"[{d.id}] {d.excerpt}" for d in retrieved_docs)
    valid_ids = [d.id for d in retrieved_docs]
    pipe_db = _format_pipe_context(compact_ctx)
    focus_line = f"\nFocus: {pinned_focus}" if pinned_focus else ""
    prev_block = (
        "\nPrev:\n" + "\n".join(f"{t['role'][0].upper()}: {t['text'][:150]}" for t in recent_turns[-2:])
        if recent_turns
        else ""
    )

    system_prompt = (
        "You are Meridian Tower Copilot for US retail & e-commerce supply chain ops. "
        "Engines: Delay risk uses XGBoost + TreeSHAP (8 params: wait time, live OpenWeather, carrier late rate, paperwork hold, mode, chilled flag, distance, checkpoints); "
        "Demand uses Sklearn Quantile GBR. "
        "Use ONLY provided Focus, SOPs, DB lines, and Prev context. Write in clear, plain English using $ USD. "
        "Keep 'answer' ultra-concise (1-3 short sentences or <=3 bullets, MAX 55 words). "
        "Return ONLY valid JSON: "
        f'{{"answer":"...", "citations":["subset of {valid_ids}"], '
        '"suggestedAction":{"label":"short CTA","tab":"overview|shipments|risk|inventory|exceptions","shipmentId":"SHP-XXXX or null"}}}'
    )
    human_prompt = f"Q: {question}{focus_line}{prev_block}\nSOPs:\n{sop_block}\nDB:\n{pipe_db}"

    providers = _configured_providers()
    chain = [
        ("nvidia", "nvidia-rag", _chat_nvidia),
        ("gemini", "gemini-rag", _chat_gemini),
        ("mistral", "mistral-rag", _chat_mistral),
        ("openai", "openai-pgvector", _chat_openai),
    ]
    errors = []

    for key_name, mode_label, fn in chain:
        if not providers[key_name]:
            continue
        if _is_in_cooldown(key_name):
            errors.append(f"{key_name.title()}: Unavailable (quota/plan cooldown)")
            continue
        try:
            raw = fn(system_prompt, human_prompt)
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL)
            if not raw.startswith("{"):
                m_json = re.search(r"\{.*\}", raw, flags=re.DOTALL)
                if m_json:
                    raw = m_json.group(0)
            parsed = json.loads(raw)

            citations = [c for c in parsed.get("citations", []) if c in valid_ids] or valid_ids[:2]
            action = parsed.get("suggestedAction") or _pick_suggested_action(question, ops_context)
            if action and action.get("shipmentId") in (None, "", "null"):
                action.pop("shipmentId", None)

            result = {
                "answer": parsed.get("answer", "").strip(),
                "citations": citations,
                "suggestedAction": action,
                "mode": mode_label,
                "fallbackReason": None,
            }
            _RESPONSE_CACHE[cache_key] = (time.monotonic(), result)
            _RESPONSE_CACHE.move_to_end(cache_key)
            if len(_RESPONSE_CACHE) > _MAX_RESP_CACHE:
                _RESPONSE_CACHE.popitem(last=False)
            return _persist_exchange(db, sess, question, result)
        except Exception as exc:
            _mark_cooldown_if_quota_or_auth(key_name, exc)
            err_msg = _short_error(exc)
            errors.append(f"{key_name.title()}: {err_msg}")
            print(f"[RAG {key_name.title()} Chat Error] {err_msg}")

    return {
        **_unavailable_response(errors),
        "pinnedFocus": pinned_focus,
    }


def match_playbook_for_incident(db: Session, text: str) -> list[dict[str, Any]]:
    """Retrieve matching US retail ops guides when logging a new exception."""
    docs = retrieve_knowledge(db, text, top_k=2)
    if not docs:
        return [
            {
                "action": "Review carrier ETA and highway/weather status",
                "citation": "Weather Guide v3.2",
                "recovery": "Pending operator review",
                "confidence": 82,
            }
        ]
    return [
        {
            "action": doc.excerpt,
            "citation": doc.id,
            "recovery": "SOP-grounded mitigation",
            "confidence": 91 - idx * 5,
        }
        for idx, doc in enumerate(docs)
    ]
