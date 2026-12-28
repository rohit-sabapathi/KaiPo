import { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Loader2,
  FileSearch,
  Scale,
  History,
  MessageSquareCode,
  AlertTriangle,
  BookmarkCheck,
  BarChart3,
  Download,
  Printer,
  FileText,
} from 'lucide-react';
import {
  analyzeSample,
  analyzeSecUrl,
  analyzeUpload,
  fetchHealth,
  fetchSamples,
  saveSnapshot,
} from './api.js';
import Header from './components/Header.jsx';
import InputStage from './components/InputStage.jsx';
import MetricsGrid from './components/MetricsGrid.jsx';
import FlagCards from './components/FlagCards.jsx';
import HedgingScorecard from './components/HedgingScorecard.jsx';
import DebateArena from './components/DebateArena.jsx';
import PromiseTracker from './components/PromiseTracker.jsx';
import AskFiling from './components/AskFiling.jsx';
import PipelineDrawer from './components/PipelineDrawer.jsx';
import GuardrailsBar from './components/GuardrailsBar.jsx';
import ChartsPanel from './components/ChartsPanel.jsx';
import HistoryCompare from './components/HistoryCompare.jsx';
import PortfolioAllocator from './components/PortfolioAllocator.jsx';
import { downloadKaiPoMemo } from './utils/exportMemo.js';

const HISTORY_KEY = 'kaipo_history_v1';

function loadHistory() {
  try {
    const raw = localStorage.getItem(HISTORY_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

const PIPELINE_STEPS = [
  '1. Gemini Flash — Multimodal & Structured JSON Extraction',
  '2. Python Engine — Deterministic Math & Forensic Ratio Audit',
  '3. Gemini Pro — Bull vs. Bear Debate & Red-Flag Synthesis',
  '4. Context Caching — Skipped for small docs / 8s timeout cap',
  '5. Analyst View & Trends — Validated Interpretation Pass',
];

function ScoreRing({ score }) {
  const r = 52;
  const circ = 2 * Math.PI * r;
  const hasScore = score !== null && score !== undefined;
  const offset = hasScore ? circ - (Math.max(0, Math.min(100, score)) / 100) * circ : circ;
  const color = !hasScore ? '#64748b' : score >= 75 ? '#10b981' : score >= 50 ? '#f59e0b' : '#ef4444';

  return (
    <div className="score-ring">
      <svg width="126" height="126" style={{ transform: 'rotate(-90deg)' }}>
        <circle cx="63" cy="63" r={r} fill="none" stroke="rgba(148,163,184,0.15)" strokeWidth="10" />
        <circle
          cx="63"
          cy="63"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
          style={{ transition: 'stroke-dashoffset 0.8s ease' }}
        />
      </svg>
      <div className="score-ring-text">
        <div className="score-num" style={{ color, fontSize: hasScore ? '2rem' : '1.15rem' }}>
          {hasScore ? score : 'N/A'}
        </div>
        <div className="score-sub">Health</div>
      </div>
    </div>
  );
}

export default function App() {
  const [health, setHealth] = useState(null);
  const [samples, setSamples] = useState([]);
  const [simpleMode, setSimpleMode] = useState(true);
  const [enableSearch, setEnableSearch] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState(0);
  const [error, setError] = useState('');
  const [analysis, setAnalysis] = useState(null);
  const [trace, setTrace] = useState([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [history, setHistory] = useState(loadHistory);
  const [uploadedPdfUrl, setUploadedPdfUrl] = useState(null);
  const [tab, setTab] = useState('overview');
  const [page, setPage] = useState('analysis');
  const [snapshotMsg, setSnapshotMsg] = useState('');

  const pushToHistory = (item) => {
    setHistory((prev) => {
      const next = [item, ...prev.filter((p) => p.analysis_id !== item.analysis_id)].slice(0, 10);
      try {
        localStorage.setItem(HISTORY_KEY, JSON.stringify(next));
      } catch {
        // ignore storage quota errors
      }
      return next;
    });
  };

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => {});
    fetchSamples()
      .then((d) => setSamples(d.samples || []))
      .catch(() => setError('Could not connect to backend at http://127.0.0.1:8000. Start FastAPI first.'));
  }, []);

  useEffect(() => {
    if (!loading) return;
    setLoadingStep(0);
    const id = setInterval(() => {
      setLoadingStep((prev) => (prev < PIPELINE_STEPS.length - 1 ? prev + 1 : prev));
    }, 2400);
    return () => clearInterval(id);
  }, [loading]);

  const handleRunSample = async (sampleId) => {
    setLoading(true);
    setError('');
    try {
      const data = await analyzeSample(sampleId, enableSearch);
      setAnalysis(data);
      setTrace(data.pipeline_trace || []);
      setUploadedPdfUrl(null);
      pushToHistory(data);
      setTab('overview');
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleRunUpload = async (formData) => {
    setLoading(true);
    setError('');
    try {
      const file = formData.get('filing');
      if (file && file.name && file.name.toLowerCase().endsWith('.pdf')) {
        if (uploadedPdfUrl) URL.revokeObjectURL(uploadedPdfUrl);
        setUploadedPdfUrl(URL.createObjectURL(file));
      } else {
        setUploadedPdfUrl(null);
      }
      const data = await analyzeUpload(formData);
      setAnalysis(data);
      setTrace(data.pipeline_trace || []);
      pushToHistory(data);
      setTab('overview');
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleRunSecUrl = async (payload) => {
    setLoading(true);
    setError('');
    setSnapshotMsg('');
    try {
      const data = await analyzeSecUrl(payload);
      setAnalysis(data);
      setTrace(data.pipeline_trace || []);
      setUploadedPdfUrl(null);
      pushToHistory(data);
      setTab('overview');
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSaveSnapshot = async () => {
    if (!analysis) return;
    setSnapshotMsg('Saving...');
    try {
      const res = await saveSnapshot(analysis.analysis_id, analysis.sample_id);
      setSnapshotMsg(`Saved: ${res.snapshot_file}`);
    } catch (e) {
      setSnapshotMsg(`Failed: ${e.message}`);
    }
  };

  const handleReset = () => {
    setPage('analysis');
    setAnalysis(null);
    setError('');
    setSnapshotMsg('');
    setTab('overview');
  };

  const handleOpenAnalysisFromAllocator = (item) => {
    setAnalysis(item);
    setTrace(item.pipeline_trace || []);
    setUploadedPdfUrl(null);
    pushToHistory(item);
    setTab('overview');
    setPage('analysis');
  };

  const verdictBadgeClass = (label) => {
    if (!label) return 'tag-neutral';
    const l = label.toLowerCase();
    if (l.includes('clean')) return 'tag-green';
    if (l.includes('mixed')) return 'tag-amber';
    return 'tag-red';
  };

  return (
    <>
      <Header
        simpleMode={simpleMode}
        setSimpleMode={setSimpleMode}
        onOpenTrace={() => setDrawerOpen(true)}
        traceCount={trace.length}
        onOpenHistory={() => setHistoryOpen(true)}
        historyCount={history.length}
        hasAnalysis={Boolean(analysis)}
        onReset={handleReset}
        page={page}
        onOpenAllocator={() => setPage('allocator')}
      />

      <main className="container">
        {page === 'allocator' ? (
          <PortfolioAllocator onOpenAnalysis={handleOpenAnalysisFromAllocator} />
        ) : (
        <>
        {error && (
          <div className="banner banner-error">
            <AlertTriangle size={16} />
            <span>{error}</span>
          </div>
        )}

        {loading && (
          <div className="card loader-box">
            <Loader2 size={34} color="#6366f1" className="spin" />
            <h2 style={{ margin: '14px 0 6px' }}>Running KaiPo Multi-Tool Pipeline...</h2>
            <p className="small muted" style={{ margin: 0 }}>
              Chaining Gemini Flash, deterministic Python verification, Search Grounding, and Pro synthesis.
            </p>
            <div className="step-list">
              {PIPELINE_STEPS.map((label, idx) => (
                <div
                  key={label}
                  className={`step-item ${idx < loadingStep ? 'done' : idx === loadingStep ? 'active' : ''}`}
                >
                  {idx < loadingStep ? (
                    <CheckCircle2 size={16} color="#10b981" />
                  ) : idx === loadingStep ? (
                    <Loader2 size={16} color="#a5b4fc" className="spin" />
                  ) : (
                    <span style={{ width: 16, textAlign: 'center' }}>·</span>
                  )}
                  <span>{label}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {!loading && !analysis && (
          <InputStage
            samples={samples}
            enableSearch={enableSearch}
            setEnableSearch={setEnableSearch}
            onRunSample={handleRunSample}
            onRunUpload={handleRunUpload}
            onRunSecUrl={handleRunSecUrl}
            health={health}
          />
        )}

        {!loading && analysis && (
          <div>
            <section className="card verdict-hero">
              <ScoreRing score={analysis.kaipo_score} />
              <div>
                <div className="row" style={{ marginBottom: 8 }}>
                  <span className={`market-badge ${analysis.market === 'IN' ? 'market-in' : 'market-us'}`}>
                    {analysis.market === 'IN' ? '🇮🇳 INDIA' : '🇺🇸 US'} · {analysis.currency}
                  </span>
                  <span className={`tag ${verdictBadgeClass(analysis.verdict_label)}`}>
                    {analysis.verdict_label}
                  </span>
                  <span className="tag tag-neutral mono">
                    {analysis.ticker} · {analysis.period}
                  </span>
                  {analysis.is_sample && <span className="tag tag-indigo">Demo Benchmark</span>}
                  {analysis.is_fallback_snapshot && (
                    <span className="tag tag-amber">Offline Fallback Snapshot</span>
                  )}
                  <button
                    type="button"
                    className="btn btn-sm no-print"
                    onClick={handleSaveSnapshot}
                    title="Save this verified analysis as an offline fallback snapshot"
                  >
                    <BookmarkCheck size={13} color="#10b981" />
                    {snapshotMsg || 'Save Snapshot'}
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm no-print"
                    onClick={() => downloadKaiPoMemo(analysis, simpleMode)}
                    title="Export complete KaiPo forensic memo as Markdown"
                  >
                    <Download size={13} color="#a5b4fc" />
                    Memo (.md)
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm no-print"
                    onClick={() => window.print()}
                    title="Print or Save as PDF"
                  >
                    <Printer size={13} color="#22d3ee" />
                    PDF
                  </button>
                  {uploadedPdfUrl && (
                    <a
                      href={uploadedPdfUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="btn btn-sm no-print"
                    >
                      <FileText size={13} color="#f59e0b" />
                      Open PDF
                    </a>
                  )}
                </div>

                <h2 style={{ margin: '0 0 6px', fontSize: '1.55rem', letterSpacing: '-0.02em' }}>
                  {analysis.company_name}
                </h2>
                <div className="row" style={{ marginBottom: 10, gap: 10 }}>
                  <span className="tag tag-indigo mono">
                    Health: {analysis.health_score !== null && analysis.health_score !== undefined
                      ? `${analysis.health_score}/100`
                      : analysis.health_detail?.status_label || 'Not enough data'}
                    {analysis.health_detail?.coverage_text ? ` · ${analysis.health_detail.coverage_text}` : ''}
                  </span>
                  <span className={`tag mono ${
                    analysis.honesty_score === null || analysis.honesty_score === undefined
                      ? 'tag-neutral'
                      : analysis.honesty_score >= 75
                        ? 'tag-green'
                        : analysis.honesty_score >= 50
                          ? 'tag-amber'
                          : 'tag-red'
                  }`}>
                    Honesty: {analysis.honesty_score !== null && analysis.honesty_score !== undefined
                      ? `${analysis.honesty_score}/100 (${analysis.honesty_detail?.testable_count || 0} tested)`
                      : 'Not enough data'}
                  </span>
                  {analysis.statement_basis && (
                    <span className="tag tag-neutral mono">{analysis.statement_basis}</span>
                  )}
                  {analysis.rulebook_version && (
                    <span className="tag tag-neutral mono">rulebook {analysis.rulebook_version}</span>
                  )}
                  {analysis.extraction_used_fallback && (
                    <span className="tag tag-amber">Fallback extraction ({analysis.extraction_model}) — not cached</span>
                  )}
                </div>
                {analysis.sector_supported === false && (
                  <div className="banner banner-warn" style={{ marginBottom: 10 }}>
                    <strong>Sector not supported yet:</strong> Banks &amp; NBFCs require specialized financial-institution metrics.
                  </div>
                )}
                {analysis.rulebook_disclaimer && (
                  <div className="xs dim" style={{ marginBottom: 8 }}>
                    {analysis.rulebook_disclaimer}
                  </div>
                )}
                <div style={{ fontWeight: 600, color: '#e2e8f0', marginBottom: 8, fontSize: '1rem' }}>
                  {simpleMode ? analysis.headline_simple : analysis.headline_analyst}
                </div>
                <p className="small muted" style={{ margin: '0 0 10px', lineHeight: 1.6 }}>
                  {simpleMode ? analysis.executive_summary_simple : analysis.executive_summary_analyst}
                </p>

                {analysis.hedging_terms_detected?.length > 0 && (
                  <div className="row">
                    <span className="xs dim">Hedging / Buzzwords Detected:</span>
                    {analysis.hedging_terms_detected.slice(0, 6).map((term) => (
                      <span key={term} className="tag tag-amber">
                        &ldquo;{term}&rdquo;
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </section>

            <nav className="tabs no-print">
              <button
                className={`tab-btn ${tab === 'overview' ? 'active' : ''}`}
                onClick={() => setTab('overview')}
              >
                <FileSearch size={15} /> Receipt Cards &amp; Math
              </button>
              <button
                className={`tab-btn ${tab === 'charts' ? 'active' : ''}`}
                onClick={() => setTab('charts')}
              >
                <BarChart3 size={15} /> Charts
              </button>
              <button
                className={`tab-btn ${tab === 'debate' ? 'active' : ''}`}
                onClick={() => setTab('debate')}
              >
                <Scale size={15} /> Bull vs. Bear Debate
              </button>
              <button
                className={`tab-btn ${tab === 'promises' ? 'active' : ''}`}
                onClick={() => setTab('promises')}
              >
                <History size={15} /> Promise Tracker ({analysis.promise_audit?.length || 0})
              </button>
              <button
                className={`tab-btn ${tab === 'ask' ? 'active' : ''}`}
                onClick={() => setTab('ask')}
              >
                <MessageSquareCode size={15} /> Ask the Filing
              </button>
            </nav>

            {tab === 'overview' && (
              <>
                {analysis.analyst_view?.enabled && analysis.analyst_view?.observations?.length > 0 && (
                  <div className="card" style={{ marginBottom: 18, borderColor: 'rgba(99, 102, 241, 0.35)' }}>
                    <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
                      <strong className="small" style={{ color: '#c7d2fe' }}>
                        Analyst View ({analysis.analyst_view.observations.length})
                      </strong>
                      <span className="tag tag-neutral xs">
                        {analysis.analyst_view.label}
                      </span>
                    </div>
                    <div style={{ display: 'grid', gap: 8 }}>
                      {analysis.analyst_view.observations.map((obs, idx) => (
                        <div key={idx} className="card-subtle">
                          <div className="row xs" style={{ justifyContent: 'space-between', marginBottom: 4 }}>
                            <strong style={{ color: '#f1f5f9' }}>{obs.headline}</strong>
                            <span className="tag tag-indigo">{obs.reading}</span>
                          </div>
                          <p className="xs muted" style={{ margin: '0 0 4px', lineHeight: 1.5 }}>{obs.explanation}</p>
                          <div className="xs dim">
                            Metrics: <span className="mono">{obs.metric_keys.join(', ')}</span> · Periods: <span className="mono">{obs.periods.join(', ')}</span> · Confirm: {obs.what_would_confirm}
                          </div>
                        </div>
                      ))}
                    </div>
                    {analysis.analyst_view.rejected_count > 0 && (
                      <div className="xs dim" style={{ marginTop: 8 }}>
                        Anti-hallucination validator rejected {analysis.analyst_view.rejected_count} unverified observation(s).
                      </div>
                    )}
                  </div>
                )}
                <MetricsGrid
                  metrics={analysis.metrics}
                  unverifiedMetrics={analysis.unverified_metrics}
                  pythonChecks={analysis.python_checks}
                  simpleMode={simpleMode}
                />
                <FlagCards flags={analysis.flags} simpleMode={simpleMode} />
                <HedgingScorecard scorecard={analysis.hedging_scorecard} simpleMode={simpleMode} />
              </>
            )}

            {tab === 'charts' && (
              <ChartsPanel metrics={analysis.metrics} currency={analysis.currency} />
            )}

            {tab === 'debate' && (
              <DebateArena
                analysisId={analysis.analysis_id}
                debate={analysis.debate}
                voiceForensics={analysis.voice_forensics}
                simpleMode={simpleMode}
                onTraceAppend={(newSteps) => setTrace((prev) => [...prev, ...newSteps])}
              />
            )}

            {tab === 'promises' && (
              <PromiseTracker items={analysis.promise_audit} simpleMode={simpleMode} />
            )}

            {tab === 'ask' && (
              <AskFiling
                analysis={analysis}
                simpleMode={simpleMode}
                onTraceAppend={(newSteps) => setTrace((prev) => [...prev, ...newSteps])}
              />
            )}

            <GuardrailsBar
              limitations={analysis.data_limitations}
              disclaimer={analysis.disclaimer}
              generatedAt={analysis.generated_at}
              isSample={analysis.is_sample}
            />
          </div>
        )}
        </>
        )}
      </main>

      <PipelineDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} trace={trace} />
      {historyOpen && (
        <HistoryCompare
          history={history}
          onSelect={(item) => {
            setAnalysis(item);
            setTrace(item.pipeline_trace || []);
            setUploadedPdfUrl(null);
            setTab('overview');
            setPage('analysis');
          }}
          onClear={() => {
            setHistory([]);
            try {
              localStorage.removeItem(HISTORY_KEY);
            } catch {
              // ignore
            }
          }}
          onClose={() => setHistoryOpen(false)}
        />
      )}
    </>
  );
}
