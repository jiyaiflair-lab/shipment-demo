# Meridian Tower — Product & Demo Guide

> **What This App Is:** An AI-powered **European Supply Chain Control Tower** (`€` Euro operations across 8 European hubs) designed to help operations teams spot delays early, prevent warehouse stockouts, and resolve disruptions with human-approved AI recommendations.

---

## 1. The Business Problem It Solves

In real-world logistics, supply chain teams normally have to check five different places—spreadsheets for warehouse stock, carrier portals for truck locations, weather/port alerts, email threads, and PDF rulebooks—only to find out *after* a shipment is already late or a factory runs out of parts.

**Meridian Tower** brings everything into **one calm Control Tower** that:
1. **Monitors** shipments and inventory across Europe in one place,
2. **Predicts** delays and stockouts *before* they break customer SLAs,
3. **Explains why** a risk exists in plain English (never a mysterious "black box" score),
4. **Recommends** fixes grounded in official European operating procedures (SOPs), and
5. **Keeps humans in control**—the AI previews and drafts actions, while a human planner approves them.

---

## 2. Key Terms You Should Know (Explained Simply)

### Supply Chain & European Logistics Terms
- **Control Tower:** A single command dashboard showing live shipments, delay risks, warehouse stock, and operational problems together.
- **OTD (On-Time Delivery %):** The percentage of shipments arriving on or before their promised deadline.
- **SLA (Service Level Agreement):** The promised delivery time and condition (e.g., arriving before a hospital or factory runs out).
- **Dwell Time:** How many hours cargo sits stuck waiting at a port, border, or warehouse gate (e.g., Rotterdam port congestion).
- **Cold-Chain & EU GDP:** Moving temperature-sensitive medicines/biologics kept strictly between `2°C` and `8°C`. **EU GDP** (*Good Distribution Practice*) is the European legal standard for keeping pharmaceuticals safe in transit.
- **EU ICS2:** *Import Control System 2*—the EU's pre-arrival customs & security screening. If a container's paperwork is flagged, it gets held at ports like Rotterdam or Antwerp.
- **Brenner Pass & Gotthard RoLa:** Major Alpine routes between Germany/Austria/Switzerland and Italy. Winter snow or truck bans at the Brenner Pass force cold-chain trucks to divert onto **RoLa** (*Rolling Highway*, putting trucks onto trains through the Gotthard tunnel).
- **Safety Stock:** The minimum emergency stock level a warehouse must never drop below.
- **Days of Supply (DoS):** How many days current warehouse stock will last at the current usage rate.
- **Lead Time:** How many days a supplier takes to deliver after you place a Purchase Order.
- **PO (Purchase Order):** The formal order sent to a supplier to restock an item.
- **Exception & Escalation:** An *exception* is any disruption needing human attention (port queue, snow ban, stockout warning). *Escalation* means sending a structured alert to the right operations team channel.
- **SOP (Standard Operating Procedure):** The company's official rulebook telling staff exactly what to do when something goes wrong (e.g., *"If a cold-chain truck is >6h late, notify the receiving dock 4h ahead"*).

### AI & Machine Learning Terms
- **Predictive Risk Score (0–100):** An ML-calculated probability that a shipment will miss its promised arrival time.
- **Explainable AI (SHAP Attribution):** A breakdown showing *which exact reasons* caused a high risk score (e.g., *Port Dwell +51%, Customs Hold +32%*).
- **What-If Simulation:** Testing a backup plan (like switching from sea feeder to electric rail) to preview the reduced risk and earlier ETA *before* approving it.
- **Confidence Band (95% Interval):** The shaded range around a demand forecast line showing realistic best-case and worst-case demand, rather than pretending the future is a single rigid number.
- **NLP (Natural Language Processing):** Teaching the app to understand normal human sentences in search bars and incident reports (recognizing cities, IDs, temperatures, and cargo types automatically).
- **RAG (Retrieval-Augmented Generation):** Instead of letting an AI chatbot guess from memory, RAG searches your company's real SOP rulebooks and live database first, then answers with verifiable citations.

---

## 3. Core Functionalities (Where They Are & What They Solve)

### A. Control Tower Overview *(Screen 1: `Control Tower`)*
- **What you see:**
  - **Afternoon Operations Brief:** A 2-sentence plain-English summary of what needs attention today.
  - **4 Live KPI Cards:** *On-Time Delivery %*, *Active Shipments*, *Predicted Delays (48h)*, and *Open Exceptions* with 7-day trend sparklines.
  - **Interactive European Corridor Map:** Shows 8 European hubs (Rotterdam, Antwerp, Hamburg, Frankfurt, Lyon, Milan, Madrid, Gdańsk) and active routes colored by status. Hovering a hub shows its live dwell time; clicking a route opens that shipment's timeline.
  - **Needs Human Attention Feed:** Prioritized cards showing the highest-risk shipments and low-stock SKUs.
- **Problem it solves:** Gives a planner complete situational awareness in 10 seconds without digging through tables.

### B. Smart Command Search & Shipment Tracking *(Top Bar + Screen 2: `Shipments`)*
- **What you see:**
  - **Natural-Language Search Bar:** Type exact IDs (`SHP-4092`) or normal phrases like *"delayed cold-chain"* or *"stockout Hamburg"*. Underneath, parsed NLP tags appear (`Hub: Hamburg`, `Intent: Inventory`) and automatically jump to the relevant tab.
  - **Shipment Ledger:** Filterable table (`All`, `In Transit`, `At Risk`, `Delayed`, `Mitigated`, `Delivered`) comparing **Planned ETA** vs. **AI-Predicted ETA** and Euro value at stake.
  - **Milestone Drawer (click any row):** Shows step-by-step checkpoints, cargo temperature/weather signals, and direct links to simulate a fix or ask Copilot.
- **Problem it solves:** Eliminates manual filtering and exposes hidden ETA slips early.

### C. Predictive Risk Detection & What-If Simulator *(Screen 3: `Risk Intelligence`)*
- **What you see:**
  - **ML Delay Risk Queue:** Ranks all shipments from highest risk to lowest, with a **`Re-run ML`** button to re-score live telemetry on demand.
  - **Explainability Card ("Why is this flagged?"):** Horizontal impact bars showing the exact factors driving the score.
  - **What-If Mitigation Simulator:** Radio buttons for backup options (e.g., *Gotthard Rail-Piggyback* vs. *Air-Charter Split*). Clicking between options recalculates the risk score live to preview the outcome.
  - **Human Approval (`Approve Mitigation Plan`):** Marks the shipment **`Mitigated`**, updates its ETA and risk score permanently in the database, and updates the Control Tower OTD % KPI.
- **Problem it solves:** Moves teams from reacting to late deliveries to choosing the best cost-vs-speed backup plan before the delay happens.

### D. Inventory & Demand Forecasting *(Screen 4: `Inventory & Forecast`)*
- **What you see:**
  - **Warehouse Inventory Health Table:** Tracks stock on hand vs. safety floor, Days-of-Supply progress bars, and status (`Healthy`, `Watch`, `Stockout Risk`, `PO Drafted`) across European warehouses (Hamburg, Milan, Frankfurt, Lyon).
  - **Probabilistic Demand Forecast Chart:** Shows 6 weeks of past actual demand, 4 weeks of AI-forecasted demand, a **shaded 95% confidence band**, and a dashed **Safety Floor** line.
  - **Interactive Demand Scenarios (`Baseline` / `+20% Surge` / `-15% Dip`) & `Re-run Forecast`:** Lets planners test what happens to stockout dates and reorder quantities if demand spikes 20%.
  - **Replenishment Card (`Approve & Draft PO`):** Recommends exact reorder quantity and supplier cost in Euros (`€`), creating a saved Purchase Order on approval.
- **Problem it solves:** Connects transit delays directly to warehouse inventory so factories and hospitals don't run out of critical components.

### E. Exception Management & Escalations *(Screen 5: `Exceptions`)*
- **What you see:**
  - **Exception Triage List:** Active disruptions with severity badges, SLA countdown timers, and NLP-extracted tags (`Port: Rotterdam`, `Compliance: EU ICS2`, `Temp: 3.8°C`).
  - **Log Incident (Live NLP Auto-Tagging):** Type any plain-English incident note; the app automatically extracts tags, sets severity (`Critical` / `Warning`), and matches relevant SOP playbooks.
  - **Corrective Playbook:** Action steps grounded in cited SOPs and past European incidents.
  - **Slack Escalation Preview:** An editable message card targeting channels like `#ops-eu-escalations` or `#cold-chain-eu`—humans review/edit the wording before clicking **Send to Slack**, which dispatches a Block Kit card and logs the escalation audit trail.
- **Problem it solves:** Standardizes crisis response using proven SOPs instead of ad-hoc guesswork.

### F. AI Supply Chain Copilot *(Right Slide-Over Drawer: `AI Copilot`)*
- **What you see:**
  - A collapsible chat assistant connected to your live database and European SOP library.
  - Shows **clickable SOP citation badges** (clicking one expands the exact rule excerpt) and **one-click action buttons** (e.g., *Simulate SHP-4092 Reroute* or *Open Inventory*).
  - Displays transparent engine badges on every reply (`Gemini + pgvector`, `Instant · 0 Tokens`, `Cached · 0 Tokens`).
- **Problem it solves:** Lets operators ask complex cross-module questions (*"Which shipments put Hamburg inventory at risk?"*) and get concise, cited answers in seconds.

### G. Light & Dark Mode *(Top-Right Sun/Moon Toggle)*
- Calm light workspace for daytime operations and low-glare slate dark mode for night shifts, remembered automatically across refreshes.

---

## 4. What Our ML & AI Models Do (And On What Data)

### 1. Delay Risk Model (`XGBoost` + `TreeSHAP`)
- **What it does:** Predicts a `0–100` probability that a shipment will be delayed, calculates confidence %, and breaks down the top contributing factors.
- **What data it uses:** Trained on **2,000 European freight corridor records** across **8 operational parameters**:
  1. Origin/hub dwell hours
  2. Corridor weather & alpine severity (`0–10`)
  3. Carrier's 30-day historical delay rate
  4. Active EU ICS2 / customs verification hold
  5. Transport mode risk (Air vs. Road vs. Ocean Feeder)
  6. EU GDP cold-chain sensitivity (`2–8°C`)
  7. Corridor distance (km)
  8. Number of cross-border / alpine checkpoints

### 2. Demand Forecasting & Reorder Model (`scikit-learn` Quantile Gradient Boosting)
- **What it does:** Predicts the next 4 weeks of SKU demand along with a **95% prediction interval** (5th to 95th percentile bounds), recalculates Days of Supply, and recommends optimal reorder quantities.
- **What data it uses:** Trained on **5,760 European weekly demand windows** using recent sales lags (`lag 1`, `lag 2`), 4-week rolling average, growth trend slope, forecast week horizon, and seasonal demand index—combined with live warehouse stock, lead times, and delayed inbound shipments.

### 3. Natural Language Understanding (`spaCy`)
- **What it does:** Parses operator search queries into structured filters/tabs and automatically extracts ports, corridors, cargo types, temperatures, durations, EU regulations, and severity from free-text incident reports.
- **What data it uses:** An English language model enhanced with **43 custom European supply-chain entity rules** (runs 100% locally with zero external API calls).

### 4. Grounded RAG Copilot (Vector Search + Multi-LLM Chain)
- **What it does:** Converts European SOP documents into `1536`-dimension semantic vectors, retrieves the most relevant SOPs for any question, combines them with a compact live snapshot of the database, and generates a concise (`<= 55` words) cited answer.
- **Smart reliability & cost optimization:**
  - **Multi-provider fallback:** Automatically tries **OpenAI** → **Google Gemini** → **Mistral** → **Local Database Fallback** so the assistant never crashes if one provider runs out of quota.
  - **Token optimization:** Greetings (`"hi"`) use **0 tokens**; repeat questions against unchanged data use a **DB-versioned cache (0 tokens, <1 ms)**; and single-ID queries send compact pipe-delimited records (~94% smaller prompts).

---

## 5. Backend & Database Architecture (In Simple Terms)

- **Backend Server (`FastAPI` in Python):** Serves all operational data, runs live ML scoring and demand forecasting, executes `spaCy` NLP parsing, orchestrates RAG Copilot calls, and enforces data validation.
- **Database (`PostgreSQL 16` + `pgvector` inside Docker):** Permanently stores all European hubs, shipments, warehouse inventory, drafted Purchase Orders, exceptions, escalation audit logs, and SOP vector embeddings. Every approval or update made in the UI persists across browser refreshes.
- **What is seeded vs. live right now:**
  - *Seeded baseline:* The initial European hubs, 6 shipments, 4 SKUs, 4 exceptions, and 6 SOP documents are seeded to give a realistic operating picture, and the ML models were trained on synthetic European logistics distributions (since no live external carrier/ERP system is attached yet).
  - *Live & persistent:* All ML risk re-scoring, What-If simulations, demand surge scenarios, `spaCy` incident tagging, Purchase Order drafts, mitigation approvals, exception resolutions, escalation logs, and `pgvector` + Gemini Copilot answers execute and save **live**.

---

## 6. Future Additions (To Extend Later)

- **Slack Webhook Escalations (Active):** Connecting `SLACK_WEBHOOK_URL` delivers live Slack Block Kit alert cards directly to your team channel alongside PostgreSQL audit logs.
- **Real-Time External Feeds:** Connecting live carrier tracking APIs (DHL/Maersk), port AIS feeds, and European weather advisories.
- **Pure-DB `spaCy` Fast Path & 2-Turn Memory:** Answering simple factual lookups directly from PostgreSQL (`0` LLM tokens) and remembering the previous question for natural follow-ups.
- **User Login & Role Permissions:** Separating planner, warehouse manager, and executive views.
