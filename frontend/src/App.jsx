import { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Loader2,
  FileSearch,
  Scale,
  History,
  Globe,
  MessageSquareCode,
  AlertTriangle,
} from 'lucide-react';
import { analyzeSample, analyzeUpload, fetchHealth, fetchSamples } from './api.js';
import Header from './components/Header.jsx';
import InputStage from './components/InputStage.jsx';
import MetricsGrid from './components/MetricsGrid.jsx';
import FlagCards from './components/FlagCards.jsx';
import DebateArena from './components/DebateArena.jsx';
import PromiseTracker from './components/PromiseTracker.jsx';
import GroundingPanel from './components/GroundingPanel.jsx';
import AskFiling from './components/AskFiling.jsx';
import PipelineDrawer from './components/PipelineDrawer.jsx';
import GuardrailsBar from './components/GuardrailsBar.jsx';

const PIPELINE_STEPS = [
  '1. Gemini Flash — Multimodal & Structured JSON Extraction',
  '2. Python Engine — Deterministic Math & Forensic Ratio Audit',
  '3. Google Search Grounding — Live Peer & News Verification',
  '4. Gemini Pro — Bull vs. Bear Debate & Red-Flag Synthesis',
  '5. Context Caching — Preparing Fast Follow-Up Q&A',
];

function ScoreRing({ score }) {
  const r = 52;
  const circ = 2 * Math.PI * r;
  const offset = circ - (Math.max(0, Math.min(100, score)) / 100) * circ;
  const color = score >= 75 ? '#10b981' : score >= 50 ? '#f59e0b' : '#ef4444';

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
        <div className="score-num" style={{ color }}>{score}</div>
        <div className="score-sub">KaiPo</div>
      </div>
    </div>
  );
}

export default function App() {
  const [health, setHealth] = useState(null);
  const [samples, setSamples] = useState([]);
  const [simpleMode, setSimpleMode] = useState(true);
  const [enableSearch, setEnableSearch] = useState(true);
  const [loading, setLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState(0);
  const [error, setError] = useState('');
  const [analysis, setAnalysis] = useState(null);
  const [trace, setTrace] = useState([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [tab, setTab] = useState('overview');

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
      const data = await analyzeUpload(formData);
      setAnalysis(data);
      setTrace(data.pipeline_trace || []);
      setTab('overview');
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setAnalysis(null);
    setError('');
    setTab('overview');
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
        hasAnalysis={Boolean(analysis)}
        onReset={handleReset}
      />

      <main className="container">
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
                </div>

                <h2 style={{ margin: '0 0 6px', fontSize: '1.55rem', letterSpacing: '-0.02em' }}>
                  {analysis.company_name}
                </h2>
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

            <nav className="tabs">
              <button
                className={`tab-btn ${tab === 'overview' ? 'active' : ''}`}
                onClick={() => setTab('overview')}
              >
                <FileSearch size={15} /> Receipt Cards &amp; Math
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
                className={`tab-btn ${tab === 'grounding' ? 'active' : ''}`}
                onClick={() => setTab('grounding')}
              >
                <Globe size={15} /> Web Grounding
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
                <MetricsGrid
                  metrics={analysis.metrics}
                  pythonChecks={analysis.python_checks}
                  simpleMode={simpleMode}
                />
                <FlagCards flags={analysis.flags} simpleMode={simpleMode} />
              </>
            )}

            {tab === 'debate' && (
              <DebateArena debate={analysis.debate} simpleMode={simpleMode} />
            )}

            {tab === 'promises' && (
              <PromiseTracker items={analysis.promise_audit} simpleMode={simpleMode} />
            )}

            {tab === 'grounding' && (
              <GroundingPanel grounding={analysis.grounding} simpleMode={simpleMode} />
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
      </main>

      <PipelineDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} trace={trace} />
    </>
  );
}
