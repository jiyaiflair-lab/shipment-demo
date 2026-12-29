import React, { useEffect, useState } from 'react';
import {
  X,
  Sparkles,
  Send,
  BookOpen,
  ArrowUpRight,
  Database,
  Pin,
  RotateCcw,
} from 'lucide-react';
import { api } from '../api/client';
import { RAG_KNOWLEDGE_CHIPS } from '../data/controlTowerData';

const QUICK_PROMPTS = [
  'Give me a 3-point action plan for today’s delayed shipments and SKU-402.',
  'Why is SHP-4092 delayed and which detour should we take?',
  'How does the LA port delay affect Chicago headphones inventory?',
];

function makeWelcomeMsg(user) {
  const firstName = user?.fullName ? user.fullName.trim().split(/\s+/)[0] : 'Planner';
  return {
    role: 'assistant',
    text: `Hello ${firstName} — I’m connected to your live US retail shipments, risk & forecast models, and playbooks. Ask me anything about today’s routes or stock levels.`,
    citations: [],
  };
}

function getSessionId() {
  try {
    let sid = localStorage.getItem('meridian_copilot_session');
    if (!sid) {
      sid = 'us-ops-main';
      localStorage.setItem('meridian_copilot_session', sid);
    }
    return sid;
  } catch {
    return 'us-ops-main';
  }
}

function generateLocalFallbackReply(prompt) {
  const q = prompt.toLowerCase();

  if (q.includes('4092') || q.includes('jacket') || q.includes('i-80') || q.includes('snow')) {
    return {
      text: 'SHP-4092 (Winter Jackets & Fleece) has an 86/100 delay risk due to heavy snow on I-80 in Nebraska. Reroute south via I-70 through Kansas City to save ~11.5 hours (+$590) and alert Chicago Hub early.',
      citations: ['Weather Guide v3.2', 'SLA Guide §5.3'],
      suggestedAction: {
        label: 'Simulate SHP-4092 Reroute',
        tab: 'risk',
        shipmentId: 'SHP-4092',
      },
    };
  }

  if (
    q.includes('los angeles') ||
    q.includes('chicago') ||
    q.includes('4108') ||
    q.includes('402') ||
    q.includes('inventory') ||
    q.includes('headphone')
  ) {
    return {
      text: 'SHP-4108 (Wireless Headphones & Speakers) is waiting in the Los Angeles port queue, tightening Chicago stock for SKU-402 (5.4 days left). Clear import paperwork, switch to BNSF freight rail, and approve a 450-unit PO with SoundWave Wholesale.',
      citations: ['Port Delay Guide §4.1', 'Incident #INC-US-194'],
      suggestedAction: { label: 'Open Inventory & Draft PO', tab: 'inventory' },
    };
  }

  return {
    text: 'Today’s priority focus:\n1. SHP-4108 (LA → Seattle): Clear paperwork and switch to BNSF rail.\n2. SHP-4092 (Denver → Chicago): Reroute south via I-70.\n3. SKU-402 (Wireless Headphones): Draft 450-unit PO with SoundWave Wholesale.',
    citations: ['Weather Guide v3.2', 'Port Delay Guide §4.1', 'Incident #INC-US-194'],
    suggestedAction: { label: 'Review Exceptions & Escalate', tab: 'exceptions' },
  };
}

export default function CopilotDrawer({
  open,
  onClose,
  backendConnected,
  user,
  pendingPrompt,
  onClearPendingPrompt,
  onActionNavigate,
}) {
  const sessionId = user?.id ? `us-ops-user-${user.id}` : getSessionId();
  const [messages, setMessages] = useState(() => [makeWelcomeMsg(user)]);
  const [pinnedFocus, setPinnedFocus] = useState(null);
  const [input, setInput] = useState('');
  const [thinking, setThinking] = useState(false);
  const [expandedCitation, setExpandedCitation] = useState(null);
  const [knowledgeDocs, setKnowledgeDocs] = useState(RAG_KNOWLEDGE_CHIPS);
  const [copilotStatus, setCopilotStatus] = useState(null);

  useEffect(() => {
    setMessages([makeWelcomeMsg(user)]);
    setPinnedFocus(null);
  }, [user?.id]);

  useEffect(() => {
    if (!open || !backendConnected) return;
    Promise.all([
      api.getKnowledge(),
      api.getCopilotStatus(),
      api.getCopilotSession(sessionId),
    ])
      .then(([docs, status, sess]) => {
        if (docs?.length) setKnowledgeDocs(docs);
        if (status) setCopilotStatus(status);
        if (sess?.pinnedFocus) setPinnedFocus(sess.pinnedFocus);
        if (sess?.recentMessages?.length) {
          setMessages([makeWelcomeMsg(user), ...sess.recentMessages]);
        }
      })
      .catch(() => {});
  }, [open, backendConnected, sessionId]);

  const handleClearMemory = async () => {
    setMessages([makeWelcomeMsg(user)]);
    setPinnedFocus(null);
    setExpandedCitation(null);
    if (backendConnected) {
      try {
        await api.clearCopilotSession(sessionId);
      } catch {
        // ignore clear errors
      }
    }
  };

  const sendMessage = async (textToSend) => {
    const clean = textToSend.trim();
    if (!clean) return;

    const recentHistory = messages.slice(-4).map((m) => ({
      role: m.role,
      text: String(m.text || '').slice(0, 180),
    }));

    setMessages((prev) => [...prev, { role: 'user', text: clean }]);
    setInput('');
    setThinking(true);

    if (backendConnected) {
      try {
        const res = await api.askCopilot(clean, recentHistory, sessionId);
        if (res.pinnedFocus !== undefined) {
          setPinnedFocus(res.pinnedFocus);
        }
        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            text: res.answer,
            citations: res.citations || [],
            suggestedAction: res.suggestedAction || null,
            mode: res.mode,
            fallbackReason: res.fallbackReason || null,
          },
        ]);
        setThinking(false);
        return;
      } catch {
        // Fall through to local fallback if API request fails
      }
    }

    setTimeout(() => {
      const reply = generateLocalFallbackReply(clean);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: reply.text,
          citations: reply.citations,
          suggestedAction: reply.suggestedAction,
          mode: 'offline-preview',
        },
      ]);
      setThinking(false);
    }, 350);
  };

  useEffect(() => {
    if (open && pendingPrompt) {
      sendMessage(pendingPrompt);
      onClearPendingPrompt();
    }
  }, [open, pendingPrompt]);

  if (!open) return null;

  const knowledgeMap = Object.fromEntries(knowledgeDocs.map((k) => [k.id, k]));

  const statusText = !backendConnected
    ? 'Offline Preview'
    : copilotStatus?.providers?.openai
    ? 'Multi-LLM RAG (OpenAI · Gemini · Mistral)'
    : copilotStatus?.providers?.gemini
    ? 'Gemini + pgvector RAG'
    : copilotStatus?.providers?.mistral
    ? 'Mistral + Live DB RAG'
    : 'Live PostgreSQL RAG Fallback';

  return (
    <aside className="flex w-96 shrink-0 flex-col border-l border-slate-200 bg-white shadow-drawer dark:border-slate-800 dark:bg-slate-900">
      {/* Header */}
      <div className="border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sparkles className="h-3.5 w-3.5" />
            </div>
            <div>
              <h2 className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                Supply Chain Copilot
              </h2>
              <p className="flex items-center gap-1 text-[11px] text-slate-500 dark:text-slate-400">
                <Database className="h-2.5 w-2.5 text-indigo-500" />
                {statusText}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1">
            <button
              onClick={handleClearMemory}
              className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
              title="Reset session memory"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={onClose}
              className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Pinned Entity Memory Pill */}
        {pinnedFocus && (
          <div className="mt-2.5 flex items-center gap-1.5 rounded-md border border-indigo-100 bg-indigo-50/60 px-2.5 py-1 text-[10px] text-indigo-800 dark:border-indigo-900/60 dark:bg-indigo-950/40 dark:text-indigo-300">
            <Pin className="h-2.5 w-2.5 shrink-0 text-indigo-500" />
            <span className="truncate font-mono">Memory: {pinnedFocus}</span>
          </div>
        )}
      </div>

      {/* Messages */}
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {messages.map((m, idx) => (
          <div
            key={idx}
            className={`flex flex-col ${
              m.role === 'user' ? 'items-end' : 'items-start'
            }`}
          >
            <div
              className={`max-w-[92%] whitespace-pre-line rounded-xl px-3.5 py-2.5 text-xs leading-relaxed ${
                m.role === 'user'
                  ? 'bg-slate-900 text-white dark:bg-indigo-600'
                  : m.mode === 'llm-unavailable'
                  ? 'border border-rose-200 bg-rose-50/70 text-rose-900 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200'
                  : 'border border-slate-200 bg-slate-50 text-slate-800 dark:border-slate-800 dark:bg-slate-800/70 dark:text-slate-200'
              }`}
            >
              {m.text}
            </div>

            {/* Grounded RAG Source Chips + Engine Mode */}
            {(m.citations?.length > 0 || m.mode) && (
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                {m.mode && (
                  <span
                    title={m.fallbackReason || m.mode}
                    className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-medium ${
                      m.mode === 'llm-unavailable'
                        ? 'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
                        : m.mode === 'local-rag-fallback' || m.mode === 'offline-preview'
                        ? 'bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
                        : 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                    }`}
                  >
                    {m.mode === 'nvidia-rag'
                      ? 'NVIDIA NIM + RAG'
                      : m.mode === 'gemini-rag'
                      ? 'Gemini + pgvector'
                      : m.mode === 'openai-pgvector'
                      ? 'OpenAI + pgvector'
                      : m.mode === 'mistral-rag'
                      ? 'Mistral + RAG'
                      : m.mode === 'instant-0-tokens'
                      ? 'Instant · 0 Tokens'
                      : m.mode === 'cached-0-tokens'
                      ? 'Cached · 0 Tokens'
                      : m.mode === 'llm-unavailable'
                      ? 'AI Unavailable'
                      : 'DB Fallback'}
                  </span>
                )}
                {m.fallbackReason && (
                  <span className="text-[10px] text-amber-700 dark:text-amber-400">
                    ({m.fallbackReason})
                  </span>
                )}
                {m.citations?.map((cid) => (
                  <button
                    key={cid}
                    onClick={() =>
                      setExpandedCitation(expandedCitation === cid ? null : cid)
                    }
                    className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50/70 px-2 py-0.5 font-mono text-[10px] font-medium text-indigo-700 hover:bg-indigo-100 dark:border-indigo-800/70 dark:bg-indigo-950/60 dark:text-indigo-300 dark:hover:bg-indigo-900/60"
                  >
                    <BookOpen className="h-2.5 w-2.5" />
                    {cid}
                  </button>
                ))}
              </div>
            )}

            {/* One-Click Navigation Action */}
            {m.suggestedAction && (
              <button
                onClick={() => onActionNavigate(m.suggestedAction)}
                className="mt-2 inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 shadow-sm hover:border-indigo-300 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-indigo-600 dark:hover:text-indigo-300"
              >
                {m.suggestedAction.label}
                <ArrowUpRight className="h-3 w-3" />
              </button>
            )}
          </div>
        ))}

        {thinking && (
          <div className="inline-flex items-center gap-2 rounded-xl border border-indigo-100 bg-indigo-50/50 px-3 py-2 text-xs text-indigo-700 dark:border-indigo-900/60 dark:bg-indigo-950/40 dark:text-indigo-300">
            <Sparkles className="h-3.5 w-3.5 animate-pulse" />
            Querying pgvector SOPs &amp; PostgreSQL…
          </div>
        )}

        {/* Expanded Citation Preview */}
        {expandedCitation && knowledgeMap[expandedCitation] && (
          <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-3 text-[11px] dark:border-indigo-800/70 dark:bg-indigo-950/40">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-indigo-950 dark:text-indigo-200">
                {knowledgeMap[expandedCitation].title}
              </span>
              <button
                onClick={() => setExpandedCitation(null)}
                className="text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            <p className="mt-1 leading-relaxed text-slate-600 dark:text-slate-300">
              {knowledgeMap[expandedCitation].excerpt}
            </p>
          </div>
        )}
      </div>

      {/* Quick Prompts + Input */}
      <div className="border-t border-slate-200 p-3.5 dark:border-slate-800">
        <div className="mb-2.5 flex flex-wrap gap-1.5">
          {QUICK_PROMPTS.map((qp) => (
            <button
              key={qp}
              onClick={() => sendMessage(qp)}
              className="truncate rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-[10px] text-slate-600 hover:border-indigo-200 hover:bg-indigo-50/50 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:border-indigo-700 dark:hover:bg-indigo-950/60 dark:hover:text-indigo-300"
            >
              {qp.length > 42 ? `${qp.slice(0, 42)}…` : qp}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          className="flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about shipments, SKUs, or SOPs..."
            className="flex-1 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:placeholder:text-slate-500 dark:focus:border-indigo-500 dark:focus:ring-indigo-900/50"
          />
          <button
            type="submit"
            className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white transition hover:bg-indigo-700"
            title="Send"
          >
            <Send className="h-3.5 w-3.5" />
          </button>
        </form>
      </div>
    </aside>
  );
}
