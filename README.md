# Meridian Tower — AI Supply Chain Control Tower (UI Prototype)

Modern, modest, human-in-the-loop yet AI-aware frontend prototype built with **React.js**, **Vite**, and **Tailwind CSS**.

## Modules Included
1. **Control Tower Overview**: Afternoon AI Operations Brief, 4 operational KPIs with trend sparklines, interactive light-mode corridor network map, and prioritized attention feed.
2. **Shipment Tracking**: Filterable shipment ledger comparing Planned ETA vs. AI-Predicted ETA, natural-language command bar (simulating spaCy intent parsing), and slide-over milestone drawer.
3. **Predictive Risk Detection**: Priority queue ranked by ML risk score, SHAP-style plain-English feature attribution, and an interactive What-If mitigation simulator with human approval.
4. **Inventory & Demand Forecasting**: Warehouse SKU health matrix, probabilistic demand chart with 95% confidence band & safety stock line, and one-click Purchase Order drafting.
5. **Exception Management**: NLP-tagged triage board, RAG-grounded corrective playbooks with SOP citations, and an editable Google Chat escalation card preview.
6. **AI Supply Chain Copilot**: Collapsible slide-over assistant with expandable RAG source citations and navigation actions.

## Running Locally

Requires **Node.js 18+** and **npm**:

```bash
npm install
npm run dev
```

Then open the local URL printed by Vite (typically `http://localhost:5173`).
