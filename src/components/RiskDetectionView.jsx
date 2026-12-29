import React, { useEffect, useState } from 'react';
import {
  ShieldAlert,
  Sparkles,
  CheckCircle2,
  Sliders,
  ArrowRight,
  RefreshCw,
  CloudSun,
} from 'lucide-react';
import { api } from '../api/client';
import { AiBadge, RiskScoreBar, StatusPill, formatCurrency } from './ui';

export default function RiskDetectionView({
  shipments,
  selectedRiskShipmentId,
  backendConnected,
  onApproveMitigation,
  onRescoreAll,
}) {
  const ranked = [...shipments].sort((a, b) => b.riskScore - a.riskScore);
  const [selectedId, setSelectedId] = useState(
    selectedRiskShipmentId || ranked[0]?.id
  );
  const [chosenMitigationId, setChosenMitigationId] = useState(null);
  const [simulation, setSimulation] = useState(null);
  const [simulating, setSimulating] = useState(false);
  const [scoringAll, setScoringAll] = useState(false);
  const [modelMeta, setModelMeta] = useState(null);
  const [weatherMode, setWeatherMode] = useState('live');
  const [weatherConfigured, setWeatherConfigured] = useState(false);

  useEffect(() => {
    if (selectedRiskShipmentId) {
      setSelectedId(selectedRiskShipmentId);
    }
  }, [selectedRiskShipmentId]);

  useEffect(() => {
    if (!backendConnected) return;
    api
      .getRiskModelInfo()
      .then((info) => setModelMeta(info))
      .catch(() => {});
    api
      .getEuropeWeather()
      .then((w) => setWeatherConfigured(Boolean(w?.configured)))
      .catch(() => {});
  }, [backendConnected]);

  const active = shipments.find((s) => s.id === selectedId) || ranked[0];

  useEffect(() => {
    if (active?.mitigations?.length) {
      const rec =
        active.mitigations.find((m) => m.recommended) || active.mitigations[0];
      setChosenMitigationId(rec.id);
    } else {
      setChosenMitigationId(null);
      setSimulation(null);
    }
  }, [active?.id]);

  // Run live XGBoost + SHAP simulation when a mitigation option is selected
  useEffect(() => {
    if (!backendConnected || !active?.id || !chosenMitigationId) {
      setSimulation(null);
      return;
    }
    let cancelled = false;
    setSimulating(true);
    api
      .simulateRisk(active.id, chosenMitigationId)
      .then((res) => {
        if (!cancelled) setSimulation(res);
      })
      .catch(() => {
        if (!cancelled) setSimulation(null);
      })
      .finally(() => {
        if (!cancelled) setSimulating(false);
      });
    return () => {
      cancelled = true;
    };
  }, [backendConnected, active?.id, chosenMitigationId]);

  const selectedMitigation = active?.mitigations?.find(
    (m) => m.id === chosenMitigationId
  );

  const handleRescoreClick = async (modeOverride = weatherMode) => {
    if (!onRescoreAll) return;
    setScoringAll(true);
    try {
      await onRescoreAll(modeOverride);
    } finally {
      setScoringAll(false);
    }
  };

  const handleWeatherModeToggle = (nextMode) => {
    setWeatherMode(nextMode);
    if (backendConnected) {
      handleRescoreClick(nextMode);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Left: ML Risk Priority Queue */}
      <div className="space-y-3 lg:col-span-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              ML Delay Risk Queue
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {modelMeta
                ? `${modelMeta.modelVersion} · ROC-AUC ${modelMeta.metrics?.roc_auc}`
                : 'XGBoost v2.4 · Scored from corridor, weather & port feeds'}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {backendConnected && weatherConfigured && (
              <div className="flex items-center rounded-md border border-slate-200 bg-slate-50 p-0.5 text-[10px] dark:border-slate-700 dark:bg-slate-800">
                <button
                  onClick={() => handleWeatherModeToggle('live')}
                  className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-medium transition ${
                    weatherMode === 'live'
                      ? 'bg-emerald-600 text-white'
                      : 'text-slate-600 dark:text-slate-300'
                  }`}
                >
                  <CloudSun className="h-3 w-3" />
                  Live Weather
                </button>
                <button
                  onClick={() => handleWeatherModeToggle('stress')}
                  className={`rounded px-2 py-0.5 font-medium transition ${
                    weatherMode === 'stress'
                      ? 'bg-amber-600 text-white'
                      : 'text-slate-600 dark:text-slate-300'
                  }`}
                >
                  Storm Stress
                </button>
              </div>
            )}
            {backendConnected && onRescoreAll && (
              <button
                onClick={() => handleRescoreClick(weatherMode)}
                disabled={scoringAll}
                className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 transition hover:border-indigo-300 hover:text-indigo-700 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-indigo-600"
              >
                <RefreshCw
                  className={`h-3 w-3 ${scoringAll ? 'animate-spin text-indigo-500' : ''}`}
                />
                {scoringAll ? 'Scoring…' : 'Re-run ML'}
              </button>
            )}
            <AiBadge label="SHAP ML" />
          </div>
        </div>

        <div className="space-y-2.5">
          {ranked.map((s) => {
            const isSelected = s.id === active?.id;
            return (
              <button
                key={s.id}
                onClick={() => setSelectedId(s.id)}
                className={`w-full rounded-xl border p-4 text-left transition ${
                  isSelected
                    ? 'border-indigo-400 bg-white ring-2 ring-indigo-100 dark:border-indigo-500 dark:bg-slate-900 dark:ring-indigo-950'
                    : 'border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-slate-900 dark:text-slate-100">
                      {s.id}
                    </span>
                    <StatusPill status={s.status} />
                  </div>
                  <RiskScoreBar score={s.riskScore} />
                </div>
                <p className="mt-2 text-xs font-medium text-slate-800 dark:text-slate-200">
                  {s.cargo} · {s.origin} → {s.destination}
                </p>
                <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
                  <span>Conf: {s.confidence}%</span>
                  <span className="font-mono">{formatCurrency(s.valueEur)} at stake</span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Right: Explainable Drivers + What-If Simulator */}
      <div className="space-y-5 lg:col-span-7">
        {active && (
          <>
            {/* Explainable Feature Attribution */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4 dark:border-slate-800">
                <div>
                  <div className="flex items-center gap-2">
                    <ShieldAlert className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                    <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                      Why {active.id} is scored {active.riskScore}/100
                    </h3>
                  </div>
                  <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                    {active.aiSummary}
                  </p>
                  <p className="mt-1 inline-flex items-center gap-1.5 text-[11px] font-medium text-slate-600 dark:text-slate-300">
                    <CloudSun className="h-3.5 w-3.5 text-indigo-500" />
                    {active.weatherSignal}
                  </p>
                </div>
                <span className="rounded-md bg-slate-100 px-2.5 py-1 font-mono text-[11px] text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  SHAP Attribution
                </span>
              </div>

              {active.riskDrivers.length > 0 ? (
                <div className="mt-4 space-y-3">
                  {active.riskDrivers.map((d) => (
                    <div key={d.factor}>
                      <div className="mb-1 flex items-center justify-between text-xs">
                        <span className="font-medium text-slate-700 dark:text-slate-300">
                          {d.factor}
                        </span>
                        <span className="font-mono text-[11px] font-semibold text-indigo-700 dark:text-indigo-400">
                          +{d.impact}% weight
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                        <div
                          className="h-full rounded-full bg-indigo-500 transition-all duration-300"
                          style={{ width: `${Math.min(100, d.impact * 1.8)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="mt-4 text-xs text-slate-500 dark:text-slate-400">
                  Zero abnormal risk signals detected for this shipment.
                </p>
              )}
            </div>

            {/* Interactive What-If Mitigation Simulator */}
            <div className="rounded-xl border border-indigo-200/80 bg-white p-5 shadow-card dark:border-indigo-900/60 dark:bg-slate-900">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Sliders className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                    What-If Mitigation Simulator
                  </h3>
                </div>
                <AiBadge
                  label={
                    simulation
                      ? `Live ${simulation.modelVersion}`
                      : 'Human Approval Required'
                  }
                  subtle
                />
              </div>

              {active.mitigations.length > 0 ? (
                <div className="mt-4 space-y-3">
                  {active.mitigations.map((m) => {
                    const checked = m.id === chosenMitigationId;
                    const liveScore =
                      checked && simulation
                        ? simulation.simulatedRiskScore
                        : m.newRiskScore;
                    return (
                      <label
                        key={m.id}
                        onClick={() => setChosenMitigationId(m.id)}
                        className={`block cursor-pointer rounded-xl border p-3.5 transition ${
                          checked
                            ? 'border-indigo-500 bg-indigo-50/40 dark:border-indigo-500 dark:bg-indigo-950/35'
                            : 'border-slate-200 hover:border-slate-300 dark:border-slate-800 dark:hover:border-slate-700'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div className="flex items-start gap-2.5">
                            <input
                              type="radio"
                              name="mitigation"
                              checked={checked}
                              onChange={() => setChosenMitigationId(m.id)}
                              className="mt-0.5 accent-indigo-600"
                            />
                            <div>
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                                  {m.label}
                                </span>
                                {m.recommended && (
                                  <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-800 dark:bg-indigo-900/70 dark:text-indigo-200">
                                    Recommended
                                  </span>
                                )}
                                {m.citation && (
                                  <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                                    {m.citation}
                                  </span>
                                )}
                              </div>
                              {m.rationale && (
                                <p className="mt-1 text-[11px] leading-snug text-slate-500 dark:text-slate-400">
                                  {m.rationale}
                                </p>
                              )}
                              <div className="mt-1.5 flex flex-wrap items-center gap-4 text-[11px] text-slate-600 dark:text-slate-400">
                                <span>
                                  Impact:{' '}
                                  <strong className="text-emerald-700 dark:text-emerald-400">
                                    {m.etaDelta}
                                  </strong>
                                </span>
                                <span>
                                  Simulated Risk:{' '}
                                  <strong className="font-mono text-slate-900 dark:text-slate-100">
                                    {simulating && checked ? '…' : `${liveScore}/100`}
                                  </strong>
                                </span>
                                <span>
                                  Cost Delta:{' '}
                                  <strong className="font-mono text-slate-900 dark:text-slate-100">
                                    {m.costDelta}
                                  </strong>
                                </span>
                              </div>
                            </div>
                          </div>
                        </div>
                      </label>
                    );
                  })}

                  {/* Before vs After Preview Bar */}
                  {selectedMitigation && (
                    <div className="mt-4 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 dark:border-slate-800 dark:bg-slate-950/60">
                      <div className="flex flex-wrap items-center gap-4 text-xs">
                        <div>
                          <span className="text-[11px] text-slate-500 dark:text-slate-400">
                            Current ETA / Risk
                          </span>
                          <p className="font-mono font-medium text-slate-700 line-through dark:text-slate-400">
                            {active.predictedEta} ({active.riskScore})
                          </p>
                        </div>
                        <ArrowRight className="h-4 w-4 text-slate-400 dark:text-slate-500" />
                        <div>
                          <span className="text-[11px] text-emerald-700 dark:text-emerald-400">
                            Simulated ETA / Risk
                          </span>
                          <p className="font-mono font-semibold text-emerald-800 dark:text-emerald-300">
                            {selectedMitigation.newPredictedEta} (
                            {simulation ? simulation.simulatedRiskScore : selectedMitigation.newRiskScore}
                            )
                          </p>
                        </div>
                      </div>

                      <button
                        onClick={() =>
                          onApproveMitigation(active.id, selectedMitigation)
                        }
                        className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white transition hover:bg-slate-800 dark:bg-indigo-600 dark:hover:bg-indigo-500"
                      >
                        <Sparkles className="h-3.5 w-3.5 text-indigo-300 dark:text-indigo-100" />
                        Approve Mitigation Plan
                      </button>
                    </div>
                  )}
                </div>
              ) : (
                <div className="mt-4 flex items-center gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50/50 p-3.5 text-xs text-emerald-800 dark:border-emerald-900/60 dark:bg-emerald-950/30 dark:text-emerald-300">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                  <span>
                    {active.status === 'Mitigated'
                      ? 'Mitigation already approved and active for this shipment.'
                      : 'Shipment is within normal SLA tolerances; no mitigation required.'}
                  </span>
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
