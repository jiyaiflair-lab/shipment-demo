import React, { useState } from 'react';
import { X, Plus, Upload, Download, Sparkles, AlertCircle, CheckCircle2 } from 'lucide-react';

const SAMPLE_CSV = `cargo,category,mode,carrier,originId,destId,plannedEta,valueEur,temperature,slaRemainingHrs
mRNA Vaccine Cryo Pallets,Cold-Chain,Road,DHL Freight EuroCold,DE-FRA,IT-MIL,2026-12-12 14:00,195000,Cold-Chain (2–8°C),28
Industrial Robotics Servos,Industrial,Road,DB Schenker EU,NL-RTM,PL-GDN,2026-12-13 09:30,112000,Ambient (15–25°C),48
EV Battery Management Units,Electronics,Air,Lufthansa Cargo,FR-LYS,ES-MAD,2026-12-11 18:00,164000,Ambient (15–25°C),24
Offshore Turbine Gearbox Parts,Industrial,Ocean,Maersk Europe Feeder,DE-HAM,BE-ANR,2026-12-13 11:00,220000,Ambient (15–25°C),42
Oncology Vial Cartons,Pharma,Road,Kuehne+Nagel Pharma,IT-MIL,DE-FRA,2026-12-12 08:30,178000,Cold-Chain (2–8°C),20`;

const CATEGORIES = ['Cold-Chain', 'Electronics', 'Automotive', 'Pharma', 'Industrial'];
const MODES = ['Road', 'Ocean', 'Air'];
const TEMPERATURES = ['Ambient (15–25°C)', 'Cold-Chain (2–8°C)', 'Frozen (-18°C)'];

function defaultPlannedEtaInput() {
  const d = new Date(Date.now() + 48 * 3600 * 1000);
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`;
}

export function NewShipmentModal({
  open,
  onClose,
  hubs = [],
  backendConnected,
  onCreate,
}) {
  const [cargo, setCargo] = useState('');
  const [category, setCategory] = useState('Cold-Chain');
  const [mode, setMode] = useState('Road');
  const [carrier, setCarrier] = useState('DHL Freight EuroCold');
  const [originId, setOriginId] = useState('DE-FRA');
  const [destId, setDestId] = useState('IT-MIL');
  const [temperature, setTemperature] = useState('Cold-Chain (2–8°C)');
  const [valueEur, setValueEur] = useState('120000');
  const [plannedEta, setPlannedEta] = useState(defaultPlannedEtaInput);
  const [slaRemainingHrs, setSlaRemainingHrs] = useState('36');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!backendConnected) {
      setError('Start the FastAPI backend to save and score new shipments in PostgreSQL.');
      return;
    }
    if (!cargo.trim() || !carrier.trim()) {
      setError('Cargo description and carrier are required.');
      return;
    }
    if (originId === destId) {
      setError('Origin and destination hubs must be different.');
      return;
    }

    setSubmitting(true);
    try {
      await onCreate({
        cargo: cargo.trim(),
        category,
        mode,
        carrier: carrier.trim(),
        originId,
        destId,
        plannedEta,
        valueEur: Number(valueEur) || 50000,
        temperature,
        slaRemainingHrs: Number(slaRemainingHrs) || 36,
      });
      setCargo('');
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to create shipment');
    } finally {
      setSubmitting(false);
    }
  };

  const inputCls =
    'w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100';
  const labelCls = 'mb-1 block text-[11px] font-medium text-slate-600 dark:text-slate-300';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div>
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              Create European Shipment
            </h3>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Automatically pulls OpenWeather telemetry &amp; runs XGBoost risk scoring
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800 dark:hover:text-slate-200"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5 p-5">
          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-800/60 dark:bg-rose-950/40 dark:text-rose-300">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div>
            <label className={labelCls}>Cargo Description</label>
            <input
              type="text"
              value={cargo}
              onChange={(e) => setCargo(e.target.value)}
              placeholder="e.g. Oncology Biologics Batch EU-92"
              className={inputCls}
              required
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className={labelCls}>Origin European Hub</label>
              <select
                value={originId}
                onChange={(e) => setOriginId(e.target.value)}
                className={inputCls}
              >
                {hubs.map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.short} ({h.id})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls}>Destination European Hub</label>
              <select
                value={destId}
                onChange={(e) => setDestId(e.target.value)}
                className={inputCls}
              >
                {hubs.map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.short} ({h.id})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className={labelCls}>Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className={inputCls}
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls}>Transport Mode</label>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                className={inputCls}
              >
                {MODES.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls}>Temperature</label>
              <select
                value={temperature}
                onChange={(e) => setTemperature(e.target.value)}
                className={inputCls}
              >
                {TEMPERATURES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className={labelCls}>Carrier</label>
              <input
                type="text"
                value={carrier}
                onChange={(e) => setCarrier(e.target.value)}
                placeholder="e.g. DHL Freight EuroCold"
                className={inputCls}
                required
              />
            </div>
            <div>
              <label className={labelCls}>Planned ETA</label>
              <input
                type="datetime-local"
                value={plannedEta}
                onChange={(e) => setPlannedEta(e.target.value)}
                className={inputCls}
                required
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className={labelCls}>Cargo Value (€ EUR)</label>
              <input
                type="number"
                min={100}
                value={valueEur}
                onChange={(e) => setValueEur(e.target.value)}
                className={inputCls}
                required
              />
            </div>
            <div>
              <label className={labelCls}>SLA Window (hours)</label>
              <input
                type="number"
                min={4}
                max={720}
                value={slaRemainingHrs}
                onChange={(e) => setSlaRemainingHrs(e.target.value)}
                className={inputCls}
                required
              />
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3.5 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-indigo-700 disabled:opacity-60"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {submitting ? 'Scoring with OpenWeather & XGBoost…' : 'Create & Score Shipment'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function ImportCsvModal({ open, onClose, backendConnected, onImport }) {
  const [csvText, setCsvText] = useState('');
  const [fileName, setFileName] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  if (!open) return null;

  const handleDownloadSample = () => {
    const blob = new Blob([SAMPLE_CSV], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'european_shipments_sample.csv';
    link.click();
    URL.revokeObjectURL(url);
  };

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setFileName(file.name);
    setError('');
    setResult(null);
    const text = await file.text();
    setCsvText(text);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setResult(null);
    if (!backendConnected) {
      setError('Start the FastAPI backend to import and score shipments in PostgreSQL.');
      return;
    }
    if (!csvText.trim()) {
      setError('Choose a CSV file or load the sample template first.');
      return;
    }
    setSubmitting(true);
    try {
      const res = await onImport(csvText);
      setResult(res);
      if (res.skipped === 0 && res.imported > 0) {
        setCsvText('');
        setFileName('');
        onClose();
      }
    } catch (err) {
      setError(err.message || 'CSV import failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="w-full max-w-xl rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div>
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              Bulk Import Shipments (CSV)
            </h3>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Each row is validated, weather-checked, ML risk-scored, and plotted on the EU map
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800 dark:hover:text-slate-200"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5 p-5">
          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-800/60 dark:bg-rose-950/40 dark:text-rose-300">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {result && (
            <div className="space-y-1 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-200">
              <div className="flex items-center gap-1.5 font-medium">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Imported {result.imported} shipment(s), skipped {result.skipped}.
              </div>
              {result.errors?.map((msg, i) => (
                <div key={i} className="font-mono text-[11px]">
                  {msg}
                </div>
              ))}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50/70 p-3 dark:border-slate-700 dark:bg-slate-800/40">
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700">
              <Upload className="h-3.5 w-3.5" />
              <span>{fileName || 'Choose .csv file'}</span>
              <input
                type="file"
                accept=".csv,text/csv"
                onChange={handleFileChange}
                className="hidden"
              />
            </label>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setCsvText(SAMPLE_CSV)}
                className="text-xs font-medium text-indigo-600 hover:text-indigo-700 dark:text-indigo-400"
              >
                Load sample into editor
              </button>
              <button
                type="button"
                onClick={handleDownloadSample}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
              >
                <Download className="h-3.5 w-3.5" /> Sample CSV
              </button>
            </div>
          </div>

          <div className="rounded-lg bg-slate-50 px-3 py-2 text-[11px] text-slate-500 dark:bg-slate-800/60 dark:text-slate-400">
            <span className="font-semibold text-slate-700 dark:text-slate-200">Valid Hub IDs:</span>{' '}
            <span className="font-mono">NL-RTM, BE-ANR, DE-HAM, DE-FRA, FR-LYS, IT-MIL, ES-MAD, PL-GDN</span>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600 dark:text-slate-300">
              CSV Content Preview / Editor
            </label>
            <textarea
              rows={6}
              value={csvText}
              onChange={(e) => setCsvText(e.target.value)}
              placeholder="Paste CSV rows or upload a .csv file above..."
              className="w-full rounded-lg border border-slate-200 bg-white p-2.5 font-mono text-[11px] text-slate-800 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
            />
          </div>

          <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3.5 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-indigo-700 disabled:opacity-60"
            >
              <Plus className="h-3.5 w-3.5" />
              {submitting ? 'Importing & Scoring…' : 'Import & Score CSV'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
