import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  BookmarkCheck,
  CheckCircle2,
  Download,
  FileText,
  Loader2,
  Printer,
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
  'Structured extraction',
  'Deterministic math verification',
  'Debate and receipt synthesis',
  'Context cache setup',
  'Analyst view validation',
];

function scoreToneClass(score) {
  if (score === null || score === undefined) return 'score-na';
  if (score >= 75) return 'score-good';
  if (score >= 50) return 'score-warn';
  return 'score-risk';
}

function verdictBadgeClass(label) {
  if (!label) return '';
  const l = label.toLowerCase();
  if (l.includes('clean') || l.includes('backed')) return 'badge-good';
  if (l.includes('mixed')) return 'badge-warn';
  return 'badge-risk';
}

export default function App() {
  const [health, setHealth] = useState(null);
  const [samples, setSamples] = useState([]);
  const [simpleMode, setSimpleMode] = useState(true);
  const [enableSearch] = useState(false);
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
      .catch(() => setError('Backend unreachable at http://127.0.0.1:8000.'));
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
    setSnapshotMsg('Saving');
    try {
      await saveSnapshot(analysis.analysis_id, analysis.sample_id);
      setSnapshotMsg('Saved');
    } catch {
      setSnapshotMsg('Failed');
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

  const tabs = [
    ['overview', 'Math & Receipts'],
    ['charts', 'Charts'],
    ['debate', 'Debate'],
    ['promises', `Promises (${analysis?.promise_audit?.length || 0})`],
    ['ask', 'Ask'],
  ];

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
          <div className="stack-lg">
            {error && (
              <div className="banner banner-risk">
                <AlertTriangle size={16} />
                <span>{error}</span>
              </div>
            )}

            {loading && (
              <section className="surface loader-box">
                <Loader2 size={28} className="spin" />
                <h2 style={{ margin: '12px 0 4px', fontSize: '1.125rem' }}>Analyzing filing</h2>
                <p className="xs muted" style={{ margin: 0 }}>
                  Running extraction, Python checks, and synthesis.
                </p>
                <div className="step-list">
                  {PIPELINE_STEPS.map((label, idx) => (
                    <div
                      key={label}
                      className={`step-item ${idx < loadingStep ? 'done' : idx === loadingStep ? 'active' : ''}`}
                    >
                      {idx < loadingStep ? (
                        <CheckCircle2 size={15} />
                      ) : idx === loadingStep ? (
                        <Loader2 size={15} className="spin" />
                      ) : (
                        <span className="mono xs">{idx + 1}</span>
                      )}
                      <span>{label}</span>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {!loading && !analysis && (
              <InputStage
                samples={samples}
                enableSearch={enableSearch}
                onRunSample={handleRunSample}
                onRunUpload={handleRunUpload}
                onRunSecUrl={handleRunSecUrl}
                health={health}
              />
            )}

            {!loading && analysis && (
              <div className="stack-lg">
                {/* Score & Verdict Hero */}
                <section className="surface verdict-card">
                  <div>
                    <div className="row">
                      <span className="badge mono">
                        {analysis.market} · {analysis.currency}
                      </span>
                      <span className={`badge ${verdictBadgeClass(analysis.verdict_label)}`}>
                        {analysis.verdict_label}
                      </span>
                      <span className="badge mono">{analysis.ticker}</span>
                      <span className="badge">{analysis.period}</span>
                      <span className="badge">{analysis.statement_basis}</span>
                      {analysis.is_fallback_snapshot && (
                        <span className="badge badge-warn">Snapshot</span>
                      )}
                    </div>

                    <h1 className="company-heading">{analysis.company_name}</h1>
                    <p className="small secondary" style={{ margin: '0 0 8px', fontWeight: 600 }}>
                      {simpleMode ? analysis.headline_simple : analysis.headline_analyst}
                    </p>
                    <p className="small muted" style={{ margin: '0 0 14px', maxWidth: '64ch' }}>
                      {simpleMode
                        ? analysis.executive_summary_simple
                        : analysis.executive_summary_analyst}
                    </p>

                    {analysis.sector_supported === false && (
                      <div className="banner banner-warn" style={{ marginBottom: 12 }}>
                        Banks and NBFCs use specialized accounting and are not scored.
                      </div>
                    )}

                    <div className="row no-print">
                      <button type="button" className="btn btn-sm" onClick={handleSaveSnapshot}>
                        <BookmarkCheck size={13} />
                        {snapshotMsg || 'Snapshot'}
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => downloadKaiPoMemo(analysis, simpleMode)}
                      >
                        <Download size={13} />
                        Memo
                      </button>
                      <button type="button" className="btn btn-sm" onClick={() => window.print()}>
                        <Printer size={13} />
                        Print
                      </button>
                      {uploadedPdfUrl && (
                        <a href={uploadedPdfUrl} target="_blank" rel="noreferrer" className="btn btn-sm">
                          <FileText size={13} />
                          Source PDF
                        </a>
                      )}
                    </div>
                  </div>

                  {/* Primary Numeric Anchor: Health + Honesty */}
                  <div className="score-pair">
                    <div className={`score-tile ${analysis.health_score !== null && analysis.health_score !== undefined && analysis.health_score < 50 ? 'score-tile-red' : ''}`}>
                      <div className="eyebrow">Health Score</div>
                      <div className="score-figure">
                        {analysis.health_score ?? 'N/A'}
                      </div>
                      <div className="xs mono" style={{ opacity: 0.82 }}>
                        {analysis.health_detail?.coverage_text || 'Not enough data'}
                      </div>
                    </div>

                    <div className={`score-tile ${analysis.honesty_score !== null && analysis.honesty_score !== undefined && analysis.honesty_score < 50 ? 'score-tile-red' : ''}`}>
                      <div className="eyebrow">Honesty Score</div>
                      <div className="score-figure">
                        {analysis.honesty_score ?? 'N/A'}
                      </div>
                      <div className="xs mono" style={{ opacity: 0.82 }}>
                        {analysis.honesty_detail?.testable_count
                          ? `${analysis.honesty_detail.testable_count} claims tested`
                          : 'No testable claims'}
                      </div>
                    </div>
                  </div>
                </section>

                {/* Tab Navigation */}
                <nav className="tab-rail no-print" aria-label="Analysis views">
                  {tabs.map(([id, label]) => (
                    <button
                      key={id}
                      type="button"
                      className={`tab-btn ${tab === id ? 'active' : ''}`}
                      onClick={() => setTab(id)}
                    >
                      {label}
                    </button>
                  ))}
                </nav>

                {tab === 'overview' && (
                  <div className="stack-lg">
                    {analysis.analyst_view?.enabled &&
                      analysis.analyst_view?.observations?.length > 0 && (
                        <section className="surface">
                          <div className="section-head">
                            <h3 className="section-title">Analyst View</h3>
                            <span className="xs dim">Interpretation only</span>
                          </div>
                          <div className="stack-sm">
                            {analysis.analyst_view.observations.map((obs, idx) => (
                              <div key={idx} className="surface-tight">
                                <div className="row-between" style={{ marginBottom: 4 }}>
                                  <strong className="small">{obs.headline}</strong>
                                  <span className="badge">{obs.reading}</span>
                                </div>
                                <p className="xs muted" style={{ margin: '0 0 4px' }}>
                                  {obs.explanation}
                                </p>
                                <div className="xs dim mono">
                                  {obs.metric_keys.join(', ')} · {obs.periods.join(', ')}
                                </div>
                              </div>
                            ))}
                          </div>
                        </section>
                      )}

                    <MetricsGrid
                      metrics={analysis.metrics}
                      unverifiedMetrics={analysis.unverified_metrics}
                      pythonChecks={analysis.python_checks}
                      simpleMode={simpleMode}
                    />
                    <FlagCards flags={analysis.flags} simpleMode={simpleMode} />
                    <HedgingScorecard scorecard={analysis.hedging_scorecard} simpleMode={simpleMode} />
                  </div>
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
          </div>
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
