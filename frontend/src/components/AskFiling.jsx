import { useState } from 'react';
import { MessageSquareCode, Send, Terminal, Zap, Globe, Loader2, ExternalLink, Gauge } from 'lucide-react';
import CommandDock from './ui/CommandDock.jsx';
import { askFiling, benchmarkCache } from '../api.js';

const SUGGESTIONS = [
  'Calculate the cash conversion ratio and what happens if receivables drop 20%.',
  'Which single executive claim looks weakest against the reported numbers?',
  'Estimate the implied gross margin shift in basis points and verify with Python.',
  'How many quarters of cash runway remain at the current burn or FCF rate?',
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
      if (res.pipeline_trace?.length && onTraceAppend) {
        onTraceAppend(res.pipeline_trace);
      }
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
      if (res.pipeline_trace?.length && onTraceAppend) {
        onTraceAppend(res.pipeline_trace);
      }
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
        <h3 className="section-title" style={{ margin: 0 }}>
          <MessageSquareCode size={16} color="#a5b4fc" />
          Ask the Filing (Context Cache + Gemini Code Execution)
        </h3>
        <span className={`tag ${analysis.cache_available ? 'tag-green' : 'tag-neutral'}`}>
          <Zap size={12} />
          {analysis.cache_available
            ? `Cache Ready (~${analysis.cache_token_estimate?.toLocaleString()} tok)`
            : `Direct Context (~${analysis.cache_token_estimate?.toLocaleString()} tok)`}
        </span>
      </div>

      <div className="row" style={{ marginBottom: 12, justifyContent: 'space-between' }}>
        <div className="row">
          <label className="checkbox-row">
            <input type="checkbox" checked={useCache} onChange={(e) => setUseCache(e.target.checked)} />
            <Zap size={13} color="#10b981" /> Use Context Cache
          </label>
          <label className="checkbox-row">
            <input type="checkbox" checked={useCodeExec} onChange={(e) => setUseCodeExec(e.target.checked)} />
            <Terminal size={13} color="#22d3ee" /> Gemini Code Execution
          </label>
          <label className="checkbox-row">
            <input type="checkbox" checked={useSearch} onChange={(e) => setUseSearch(e.target.checked)} />
            <Globe size={13} color="#a5b4fc" /> Google Search
          </label>
        </div>
        <button
          type="button"
          className="btn btn-sm"
          onClick={handleBenchmark}
          disabled={benchLoading}
          title="Compare uncached vs. cached Gemini latency and token usage"
        >
          {benchLoading ? <Loader2 size={13} className="spin" /> : <Gauge size={13} color="#22d3ee" />}
          Benchmark Cache
        </button>
      </div>

      {bench && (
        <div className="card-subtle" style={{ marginBottom: 14, borderColor: 'rgba(34, 211, 238, 0.35)' }}>
          <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
            <strong className="xs" style={{ color: '#22d3ee' }}>Context Cache Benchmark</strong>
            {bench.speedup_pct !== null && bench.speedup_pct !== undefined && (
              <span className={`tag ${bench.speedup_pct >= 0 ? 'tag-green' : 'tag-amber'} mono`}>
                {bench.speedup_pct >= 0 ? `${bench.speedup_pct}% faster` : `${bench.speedup_pct}%`}
              </span>
            )}
          </div>
          <div className="row xs mono" style={{ gap: 16, marginBottom: 8 }}>
            <span>Uncached: <strong>{bench.uncached_ms} ms</strong> ({bench.uncached_tokens_in ?? '—'} tok)</span>
            {bench.cached_ms !== null && bench.cached_ms !== undefined && (
              <span style={{ color: '#6ee7b7' }}>
                Cached: <strong>{bench.cached_ms} ms</strong> ({bench.cached_tokens_in ?? '—'} fresh tok)
              </span>
            )}
            {bench.tokens_saved !== null && bench.tokens_saved !== undefined && (
              <span style={{ color: '#a5b4fc' }}>Saved: <strong>{bench.tokens_saved} tok</strong></span>
            )}
          </div>
          {bench.uncached_ms > 0 && (
            <div style={{ display: 'grid', gap: 5, marginBottom: 8 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className="xs dim" style={{ width: 64 }}>Uncached</span>
                <div style={{ flex: 1, height: 8, borderRadius: 999, background: 'rgba(148,163,184,0.12)', overflow: 'hidden' }}>
                  <div
                    style={{
                      width: `${Math.max(6, (bench.uncached_ms / Math.max(bench.uncached_ms, bench.cached_ms || 1)) * 100)}%`,
                      height: '100%',
                      background: '#64748b',
                      borderRadius: 999,
                    }}
                  />
                </div>
              </div>
              {bench.cached_ms !== null && bench.cached_ms !== undefined && (
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span className="xs dim" style={{ width: 64 }}>Cached</span>
                  <div style={{ flex: 1, height: 8, borderRadius: 999, background: 'rgba(148,163,184,0.12)', overflow: 'hidden' }}>
                    <div
                      style={{
                        width: `${Math.max(6, (bench.cached_ms / Math.max(bench.uncached_ms, bench.cached_ms || 1)) * 100)}%`,
                        height: '100%',
                        background: 'linear-gradient(90deg, #10b981, #22d3ee)',
                        borderRadius: 999,
                        transition: 'width 0.5s ease',
                      }}
                    />
                  </div>
                </div>
              )}
            </div>
          )}
          <div className="xs dim">{bench.note}</div>
        </div>
      )}

      <CommandDock className="mb-3">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitQuestion();
          }}
          className="flex flex-col gap-2 sm:flex-row sm:items-center"
        >
          <input
            className="w-full bg-transparent px-2.5 py-1.5 text-sm text-white placeholder:text-zinc-500 outline-none"
            placeholder="Ask any forensic or math question about this filing..."
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button type="submit" className="btn btn-primary shrink-0 justify-center" disabled={loading || !question.trim()}>
            {loading ? <Loader2 size={14} className="spin" /> : <Send size={14} />}
            Ask
          </button>
        </form>
      </CommandDock>

      <div className="row" style={{ marginBottom: 16 }}>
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

      {err && <div className="banner banner-error">{err}</div>}

      <div style={{ display: 'grid', gap: 14 }}>
        {history.map((item, idx) => (
          <div key={idx} className="card-subtle">
            <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
              <strong className="small" style={{ color: '#c7d2fe' }}>Q: {item.question}</strong>
              <div className="row mono xs">
                <span className={`tag ${item.cache_hit ? 'tag-green' : 'tag-neutral'}`}>
                  {item.cache_hit ? 'CACHE HIT' : 'DIRECT'}
                </span>
                <span className="tag tag-indigo">{item.latency_ms} ms</span>
              </div>
            </div>

            <p className="small" style={{ margin: 0, lineHeight: 1.6, whiteSpace: 'pre-wrap' }}>
              {simpleMode ? item.answer_simple : item.answer_analyst}
            </p>

            {item.python_code && (
              <details style={{ marginTop: 10 }} open>
                <summary className="xs" style={{ color: '#22d3ee', cursor: 'pointer', fontWeight: 600 }}>
                  Executed Python Code (Gemini Code Execution Tool)
                </summary>
                <pre className="code-block">{item.python_code}</pre>
                {item.python_output && (
                  <pre className="code-block" style={{ color: '#6ee7b7' }}>
                    Output: {item.python_output}
                  </pre>
                )}
              </details>
            )}

            {item.sources?.length > 0 && (
              <div className="row" style={{ marginTop: 10 }}>
                {item.sources.map((src, i) => (
                  <a key={i} href={src.url} target="_blank" rel="noreferrer" className="tag tag-neutral xs">
                    {src.title} <ExternalLink size={11} />
                  </a>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
