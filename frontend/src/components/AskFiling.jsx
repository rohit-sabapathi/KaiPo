import { useState } from 'react';
import { ExternalLink, Loader2, Send } from 'lucide-react';
import { askFiling, benchmarkCache } from '../api.js';

const SUGGESTIONS = [
  'Calculate cash conversion and test a 20% drop in receivables.',
  'Which executive claim has the weakest numeric backing?',
  'Verify gross margin change in basis points with Python.',
  'Estimate cash runway at current burn rate.',
];

export default function AskFiling({ analysis, simpleMode, onTraceAppend }) {
  const [question, setQuestion] = useState('');
  const [useCache, setUseCache] = useState(true);
  const [useCodeExec, setUseCodeExec] = useState(true);
  const [useSearch, setUseSearch] = useState(false);
  const [loading, setLoading] = useState(false);
  const [benchLoading, setBenchLoading] = useState(false);
  const [bench, setBench] = useState(null);
  const [err, setErr] = useState('');
  const [history, setHistory] = useState([]);

  const handleBenchmark = async () => {
    if (benchLoading) return;
    setBenchLoading(true);
    setErr('');
    try {
      const res = await benchmarkCache({
        analysis_id: analysis.analysis_id,
        question: question.trim() || undefined,
      });
      setBench(res);
      if (res.pipeline_trace?.length && onTraceAppend) onTraceAppend(res.pipeline_trace);
    } catch (e) {
      setErr(e.message);
    } finally {
      setBenchLoading(false);
    }
  };

  const submitQuestion = async (qText) => {
    const clean = (qText ?? question).trim();
    if (!clean || loading) return;
    setLoading(true);
    setErr('');
    try {
      const res = await askFiling({
        analysis_id: analysis.analysis_id,
        question: clean,
        use_cache: useCache,
        use_code_execution: useCodeExec,
        use_search: useSearch,
      });
      setHistory((prev) => [{ question: clean, ...res }, ...prev]);
      setQuestion('');
      if (res.pipeline_trace?.length && onTraceAppend) onTraceAppend(res.pipeline_trace);
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="surface stack-md">
      <div className="row-between">
        <h2 className="section-title">Ask the Filing</h2>
        <span className={`badge mono ${analysis.cache_available ? 'badge-good' : ''}`}>
          {analysis.cache_available ? 'Cache ready' : 'Direct context'} · ~{analysis.cache_token_estimate?.toLocaleString()} tok
        </span>
      </div>

      <div className="row-between">
        <div className="row">
          <label className="checkbox-row">
            <input type="checkbox" checked={useCache} onChange={(e) => setUseCache(e.target.checked)} />
            Context cache
          </label>
          <label className="checkbox-row">
            <input type="checkbox" checked={useCodeExec} onChange={(e) => setUseCodeExec(e.target.checked)} />
            Code execution
          </label>
          <label className="checkbox-row">
            <input type="checkbox" checked={useSearch} onChange={(e) => setUseSearch(e.target.checked)} />
            Web search
          </label>
        </div>
        <button type="button" className="btn btn-sm" onClick={handleBenchmark} disabled={benchLoading}>
          {benchLoading ? <Loader2 size={12} className="spin" /> : null}
          Benchmark Cache
        </button>
      </div>

      {bench && (
        <div className="surface-inset stack-sm">
          <div className="row-between">
            <span className="eyebrow">Cache Benchmark</span>
            {bench.speedup_pct !== null && bench.speedup_pct !== undefined && (
              <span className={`badge mono ${bench.speedup_pct >= 0 ? 'badge-good' : 'badge-warn'}`}>
                {bench.speedup_pct >= 0 ? `${bench.speedup_pct}% faster` : `${bench.speedup_pct}%`}
              </span>
            )}
          </div>
          <div className="row mono xs secondary" style={{ gap: 16 }}>
            <span>Uncached {bench.uncached_ms} ms ({bench.uncached_tokens_in ?? '—'} tok)</span>
            {bench.cached_ms !== null && bench.cached_ms !== undefined && (
              <span>Cached {bench.cached_ms} ms ({bench.cached_tokens_in ?? '—'} tok)</span>
            )}
            {bench.tokens_saved !== null && bench.tokens_saved !== undefined && (
              <span>Saved {bench.tokens_saved} tok</span>
            )}
          </div>
          <div className="xs dim">{bench.note}</div>
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitQuestion();
        }}
        className="lookup-bar"
      >
        <input
          className="input"
          placeholder="Ask a question about this filing..."
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button type="submit" className="btn btn-primary" disabled={loading || !question.trim()}>
          {loading ? <Loader2 size={14} className="spin" /> : <Send size={14} />}
          Ask
        </button>
      </form>

      <div className="row">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            type="button"
            className="btn btn-sm"
            onClick={() => submitQuestion(s)}
            disabled={loading}
          >
            {s}
          </button>
        ))}
      </div>

      {err && <div className="banner banner-risk">{err}</div>}

      <div className="stack-md">
        {history.map((item, idx) => (
          <div key={idx} className="surface-tight stack-sm">
            <div className="row-between">
              <strong className="small">Q: {item.question}</strong>
              <div className="row mono xs">
                <span className={`badge ${item.cache_hit ? 'badge-good' : ''}`}>
                  {item.cache_hit ? 'Cache hit' : 'Direct'}
                </span>
                <span className="badge">{item.latency_ms} ms</span>
              </div>
            </div>

            <p className="small secondary" style={{ margin: 0, whiteSpace: 'pre-wrap' }}>
              {simpleMode ? item.answer_simple : item.answer_analyst}
            </p>

            {item.python_code && (
              <details open>
                <summary className="eyebrow" style={{ cursor: 'pointer' }}>Python code</summary>
                <pre className="code-block">{item.python_code}</pre>
                {item.python_output && (
                  <pre className="code-block">Output: {item.python_output}</pre>
                )}
              </details>
            )}

            {item.sources?.length > 0 && (
              <div className="row">
                {item.sources.map((src, i) => (
                  <a key={i} href={src.url} target="_blank" rel="noreferrer" className="badge">
                    {src.title} <ExternalLink size={10} />
                  </a>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
