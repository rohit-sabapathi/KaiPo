import { useState } from 'react';
import { MessageSquareCode, Send, Terminal, Zap, Globe, Loader2, ExternalLink } from 'lucide-react';
import { askFiling } from '../api.js';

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
  const [err, setErr] = useState('');
  const [history, setHistory] = useState([]);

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

      <div className="row" style={{ marginBottom: 12 }}>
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

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitQuestion();
        }}
        className="row"
        style={{ flexWrap: 'nowrap', marginBottom: 10 }}
      >
        <input
          className="input"
          placeholder="Ask any forensic or math question about this filing..."
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button type="submit" className="btn btn-primary" disabled={loading || !question.trim()}>
          {loading ? <Loader2 size={15} className="spin" /> : <Send size={15} />}
          Ask
        </button>
      </form>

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
