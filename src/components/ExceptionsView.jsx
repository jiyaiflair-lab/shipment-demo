import React, { useEffect, useState } from 'react';
import {
  BellRing,
  BookOpen,
  CheckCircle2,
  Clock,
  MessageSquare,
  Plus,
  RefreshCw,
  Send,
  Sparkles,
} from 'lucide-react';
import { api } from '../api/client';
import { AiBadge, StatusPill } from './ui';

export default function ExceptionsView({
  exceptions,
  backendConnected,
  onSendChatAlert,
  onResolveException,
  onRetagNlp,
  onCreateException,
}) {
  const [selectedId, setSelectedId] = useState(exceptions[0]?.id);
  const [draftMessages, setDraftMessages] = useState({});
  const [retagging, setRetagging] = useState(false);
  const [sending, setSending] = useState(false);
  const [webhookStatus, setWebhookStatus] = useState(null);
  const [logs, setLogs] = useState([]);
  const [showNewForm, setShowNewForm] = useState(false);
  const [newForm, setNewForm] = useState({
    shipmentId: 'SHP-4092',
    title: '',
    description: '',
    chatChannel: '#ops-eu-escalations',
  });

  const active = exceptions.find((e) => e.id === selectedId) || exceptions[0];

  useEffect(() => {
    if (active && draftMessages[active.id] === undefined) {
      setDraftMessages((prev) => ({
        ...prev,
        [active.id]: active.defaultChatMessage,
      }));
    }
  }, [active, draftMessages]);

  useEffect(() => {
    if (!backendConnected) return;
    api
      .getEscalationStatus()
      .then((res) => setWebhookStatus(res))
      .catch(() => {});
  }, [backendConnected]);

  useEffect(() => {
    if (!backendConnected || !active?.id) {
      setLogs([]);
      return;
    }
    api
      .getExceptionLogs(active.id)
      .then((res) => setLogs(Array.isArray(res) ? res : []))
      .catch(() => setLogs([]));
  }, [backendConnected, active?.id, active?.escalatedAt]);

  const currentMessage = active
    ? draftMessages[active.id] ?? active.defaultChatMessage
    : '';

  const handleSendAlert = async () => {
    if (!active || sending) return;
    setSending(true);
    try {
      await onSendChatAlert(active.id, currentMessage);
      if (backendConnected) {
        const updatedLogs = await api.getExceptionLogs(active.id);
        setLogs(Array.isArray(updatedLogs) ? updatedLogs : []);
      }
    } finally {
      setSending(false);
    }
  };

  const handleRetag = async () => {
    if (!onRetagNlp) return;
    setRetagging(true);
    try {
      await onRetagNlp();
    } finally {
      setRetagging(false);
    }
  };

  const handleCreateSubmit = async (e) => {
    e.preventDefault();
    if (!newForm.title.trim() || !newForm.description.trim() || !onCreateException) {
      return;
    }
    const created = await onCreateException(newForm);
    if (created?.id) {
      setSelectedId(created.id);
    }
    setNewForm({
      shipmentId: 'SHP-4092',
      title: '',
      description: '',
      chatChannel: '#ops-eu-escalations',
    });
    setShowNewForm(false);
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Left: Exception Triage List */}
      <div className="space-y-3 lg:col-span-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              Exception Triage
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              spaCy entity extraction + SLA prioritization
            </p>
          </div>
          {backendConnected && (
            <div className="flex items-center gap-1.5">
              {onRetagNlp && (
                <button
                  onClick={handleRetag}
                  disabled={retagging}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 transition hover:border-indigo-300 hover:text-indigo-700 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <RefreshCw
                    className={`h-3 w-3 ${retagging ? 'animate-spin text-indigo-500' : ''}`}
                  />
                  {retagging ? 'Tagging…' : 'Re-run spaCy'}
                </button>
              )}
              {onCreateException && (
                <button
                  onClick={() => setShowNewForm((s) => !s)}
                  className="inline-flex items-center gap-1 rounded-md bg-slate-900 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-slate-800 dark:bg-indigo-600 dark:hover:bg-indigo-500"
                >
                  <Plus className="h-3 w-3" />
                  Log Incident
                </button>
              )}
            </div>
          )}
        </div>

        {/* Collapsible Live spaCy Incident Logger */}
        {showNewForm && (
          <form
            onSubmit={handleCreateSubmit}
            className="space-y-2.5 rounded-xl border border-indigo-200 bg-indigo-50/40 p-3.5 text-xs dark:border-indigo-900/70 dark:bg-indigo-950/30"
          >
            <div className="flex items-center justify-between">
              <span className="font-semibold text-indigo-950 dark:text-indigo-200">
                New Disruption (spaCy Auto-Tags &amp; Severity)
              </span>
              <AiBadge label="spaCy NER" subtle />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                value={newForm.shipmentId}
                onChange={(e) =>
                  setNewForm((f) => ({ ...f, shipmentId: e.target.value }))
                }
                placeholder="SHP-4092 or SKU-402"
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
              />
              <input
                type="text"
                value={newForm.chatChannel}
                onChange={(e) =>
                  setNewForm((f) => ({ ...f, chatChannel: e.target.value }))
                }
                placeholder="#ops-eu-escalations"
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
              />
            </div>
            <input
              type="text"
              required
              value={newForm.title}
              onChange={(e) => setNewForm((f) => ({ ...f, title: e.target.value }))}
              placeholder="e.g., Rotterdam cold-chain customs hold +14h"
              className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
            />
            <textarea
              rows={2}
              required
              value={newForm.description}
              onChange={(e) =>
                setNewForm((f) => ({ ...f, description: e.target.value }))
              }
              placeholder="Describe the issue (e.g., EU ICS2 hold on biologics at 4.2°C by DHL)..."
              className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowNewForm(false)}
                className="rounded-md px-2.5 py-1 text-[11px] text-slate-600 hover:bg-slate-200/70 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-md bg-indigo-600 px-3 py-1 text-[11px] font-medium text-white hover:bg-indigo-700"
              >
                Extract Tags &amp; Save
              </button>
            </div>
          </form>
        )}

        <div className="space-y-2.5">
          {exceptions.map((exc) => {
            const isSelected = exc.id === active?.id;
            return (
              <button
                key={exc.id}
                onClick={() => setSelectedId(exc.id)}
                className={`w-full rounded-xl border p-4 text-left transition ${
                  isSelected
                    ? 'border-indigo-400 bg-white ring-2 ring-indigo-100 dark:border-indigo-500 dark:bg-slate-900 dark:ring-indigo-950'
                    : 'border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-slate-900 dark:text-slate-100">
                      {exc.id}
                    </span>
                    <StatusPill
                      status={exc.status === 'Resolved' ? 'Resolved' : exc.severity}
                    />
                  </div>
                  <span className="flex items-center gap-1 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                    <Clock className="h-3 w-3" />
                    {exc.slaTimer}
                  </span>
                </div>

                <p className="mt-2 text-xs font-semibold text-slate-900 dark:text-slate-100">
                  {exc.title}
                </p>

                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {exc.nlpEntities.map((ent) => (
                    <span
                      key={ent}
                      className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                    >
                      {ent}
                    </span>
                  ))}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Right: RAG Corrective Playbook + Slack Escalation Card */}
      {active && (
        <div className="space-y-5 lg:col-span-7">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-100 pb-4 dark:border-slate-800">
              <div>
                <div className="flex items-center gap-2">
                  <BellRing className="h-4 w-4 text-rose-500" />
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {active.title}
                  </h3>
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                  {active.description}
                </p>
              </div>
              {active.status !== 'Resolved' && (
                <button
                  onClick={() => onResolveException(active.id)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
                >
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                  Mark Resolved
                </button>
              )}
            </div>

            <div className="mt-4">
              <div className="mb-3 flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-800 dark:text-slate-200">
                  Recommended Corrective Playbook
                </span>
                <AiBadge label="pgvector RAG Citations" subtle />
              </div>

              <div className="space-y-2.5">
                {active.ragActions.map((act, idx) => (
                  <div
                    key={idx}
                    className="rounded-xl border border-indigo-100 bg-indigo-50/35 p-3.5 dark:border-indigo-900/60 dark:bg-indigo-950/30"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <p className="text-xs font-medium text-slate-900 dark:text-slate-100">
                        {act.action}
                      </p>
                      <span className="shrink-0 font-mono text-[11px] font-semibold text-indigo-700 dark:text-indigo-300">
                        {act.confidence}% match
                      </span>
                    </div>
                    <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px] text-slate-500 dark:text-slate-400">
                      <span className="inline-flex items-center gap-1 rounded border border-indigo-200/70 bg-white px-2 py-0.5 font-mono text-indigo-700 dark:border-indigo-800/70 dark:bg-slate-900 dark:text-indigo-300">
                        <BookOpen className="h-3 w-3" />
                        {act.citation}
                      </span>
                      <span>Estimated Impact: {act.recovery}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <MessageSquare className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Slack Escalation Preview
                </h3>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {webhookStatus && (
                  <span
                    className={`rounded-md px-2 py-0.5 text-[11px] font-medium ${
                      webhookStatus.configured
                        ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:ring-emerald-800'
                        : 'bg-amber-50 text-amber-700 ring-1 ring-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:ring-amber-800'
                    }`}
                  >
                    {webhookStatus.configured
                      ? `Live: ${webhookStatus.label}`
                      : 'Local Audit Mode (Set SLACK_WEBHOOK_URL)'}
                  </span>
                )}
                <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  Channel: {active.chatChannel}
                </span>
              </div>
            </div>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Review or edit the AI-drafted alert before dispatching live to your Slack
              channel.
            </p>

            <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50/80 p-4 dark:border-slate-800 dark:bg-slate-950/60">
              <div className="mb-2 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="flex h-6 w-6 items-center justify-center rounded-md bg-slate-900 text-[10px] font-bold text-white dark:bg-indigo-600">
                    MT
                  </span>
                  <span className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                    Meridian Tower Bot
                  </span>
                  <span className="rounded bg-slate-200/80 px-1.5 py-0.5 text-[10px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                    APP
                  </span>
                </div>
                <span className="inline-flex items-center gap-1 text-[11px] text-indigo-600 dark:text-indigo-400">
                  <Sparkles className="h-3 w-3" />
                  AI Drafted
                </span>
              </div>

              <textarea
                rows={3}
                value={currentMessage}
                onChange={(e) =>
                  setDraftMessages((prev) => ({
                    ...prev,
                    [active.id]: e.target.value,
                  }))
                }
                className="w-full rounded-lg border border-slate-200 bg-white p-2.5 text-xs leading-relaxed text-slate-800 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:focus:border-indigo-500 dark:focus:ring-indigo-900/50"
              />

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                {active.escalated ? (
                  <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700 dark:text-emerald-400">
                    <CheckCircle2 className="h-4 w-4" />
                    {active.lastDeliveryMode === 'slack'
                      ? `Delivered live to Slack (${active.escalatedAt})`
                      : `Recorded in PostgreSQL (${active.escalatedAt})`}
                  </span>
                ) : (
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    {webhookStatus?.configured
                      ? 'Ready to post Block Kit card to Slack'
                      : 'Webhook payload ready · Saves to PostgreSQL audit log'}
                  </span>
                )}

                <button
                  onClick={handleSendAlert}
                  disabled={sending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-medium text-white transition hover:bg-emerald-700 disabled:opacity-60"
                >
                  <Send className="h-3.5 w-3.5" />
                  {sending
                    ? 'Sending to Slack…'
                    : active.escalated
                    ? 'Resend to Slack'
                    : 'Send to Slack'}
                </button>
              </div>
            </div>

            {logs.length > 0 && (
              <div className="mt-4 border-t border-slate-100 pt-3.5 dark:border-slate-800">
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                  Escalation Audit Log ({logs.length})
                </p>
                <div className="space-y-1.5">
                  {logs.slice(0, 4).map((lg) => (
                    <div
                      key={lg.id}
                      className="flex items-start justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2 text-[11px] dark:bg-slate-800/60"
                    >
                      <div className="min-w-0 flex-1">
                        <span className="font-mono font-medium text-slate-700 dark:text-slate-200">
                          {lg.channel}
                        </span>
                        <span className="mx-1.5 text-slate-400">·</span>
                        <span className="text-slate-600 dark:text-slate-300">
                          {lg.message}
                        </span>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        <span
                          className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-medium ${
                            lg.deliveryMode === 'slack'
                              ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
                              : 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300'
                          }`}
                        >
                          {lg.deliveryMode}
                        </span>
                        <span className="font-mono text-[10px] text-slate-400">
                          {lg.createdAt}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
