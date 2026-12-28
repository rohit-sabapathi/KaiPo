import { useState, useRef, useEffect } from 'react';
import { Scale, TrendingUp, TrendingDown, ShieldAlert, Volume2, Square, Loader2, Sparkles } from 'lucide-react';
import { generateVoiceDebate } from '../api.js';

export default function DebateArena({ analysisId, debate, simpleMode, onTraceAppend }) {
  const [voiceLoading, setVoiceLoading] = useState(false);
  const [voiceData, setVoiceData] = useState(null);
  const [voiceErr, setVoiceErr] = useState('');
  const [speakingIdx, setSpeakingIdx] = useState(-1);
  const [browserPlaying, setBrowserPlaying] = useState(false);
  const audioRef = useRef(null);

  useEffect(() => {
    return () => {
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    };
  }, []);

  const stopSpeech = () => {
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }
    setBrowserPlaying(false);
    setSpeakingIdx(-1);
  };

  const playWithBrowserVoices = (lines) => {
    if (!window.speechSynthesis || !lines?.length) return;
    stopSpeech();
    setBrowserPlaying(true);
    const voices = window.speechSynthesis.getVoices();
    const enVoices = voices.filter((v) => v.lang?.toLowerCase().startsWith('en'));
    const bullVoice = enVoices[0] || voices[0] || null;
    const bearVoice = enVoices[1] || enVoices[0] || voices[0] || null;

    let idx = 0;
    const next = () => {
      if (idx >= lines.length) {
        setBrowserPlaying(false);
        setSpeakingIdx(-1);
        return;
      }
      const line = lines[idx];
      setSpeakingIdx(idx);
      const utter = new SpeechSynthesisUtterance(line.text);
      utter.rate = 1.05;
      if (line.speaker === 'Bull') {
        if (bullVoice) utter.voice = bullVoice;
        utter.pitch = 1.08;
      } else if (line.speaker === 'Bear') {
        if (bearVoice) utter.voice = bearVoice;
        utter.pitch = 0.88;
      } else {
        utter.pitch = 1.0;
      }
      utter.onend = () => {
        idx += 1;
        next();
      };
      utter.onerror = () => {
        setBrowserPlaying(false);
        setSpeakingIdx(-1);
      };
      window.speechSynthesis.speak(utter);
    };
    next();
  };

  const handleGenerateVoiceDebate = async () => {
    if (voiceLoading || !analysisId) return;
    stopSpeech();
    setVoiceLoading(true);
    setVoiceErr('');
    try {
      const res = await generateVoiceDebate({ analysis_id: analysisId, use_tts: true });
      setVoiceData(res);
      if (res.pipeline_trace?.length && onTraceAppend) {
        onTraceAppend(res.pipeline_trace);
      }
    } catch (e) {
      setVoiceErr(e.message);
    } finally {
      setVoiceLoading(false);
    }
  };

  const total = Math.max(1, (debate.bull_score || 0) + (debate.bear_score || 0));
  const bullPct = Math.round(((debate.bull_score || 50) / total) * 100);
  const bearPct = 100 - bullPct;

  return (
    <div>
      <div className="card" style={{ marginBottom: 18 }}>
        <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
          <h3 className="section-title" style={{ margin: 0 }}>
            <Scale size={16} color="#a5b4fc" />
            Grounded Bull vs. Bear Arbiter Verdict
          </h3>
          <div className="row mono xs">
            <span style={{ color: '#6ee7b7' }}>BULL {debate.bull_score}/100</span>
            <span className="dim">vs</span>
            <span style={{ color: '#fca5a5' }}>BEAR {debate.bear_score}/100</span>
          </div>
        </div>

        <div className="debate-bar-wrap">
          <div className="debate-bar">
            <div style={{ width: `${bullPct}%`, background: 'linear-gradient(90deg, #059669, #10b981)' }} />
            <div style={{ width: `${bearPct}%`, background: 'linear-gradient(90deg, #ef4444, #b91c1c)' }} />
          </div>
        </div>

        <p className="small" style={{ margin: 0, lineHeight: 1.6, color: '#e2e8f0' }}>
          {simpleMode ? debate.verdict_simple : debate.verdict_analyst}
        </p>

        <div className="row" style={{ marginTop: 14, justifyContent: 'space-between' }}>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={handleGenerateVoiceDebate}
            disabled={voiceLoading || !analysisId}
          >
            {voiceLoading ? <Loader2 size={14} className="spin" /> : <Sparkles size={14} />}
            {voiceData ? 'Regenerate Voice Debate' : 'Generate Bull vs. Bear Voice Debate'}
          </button>
          {voiceData && (
            <div className="row">
              <span className={`tag ${voiceData.tts_status === 'gemini_tts' ? 'tag-green' : 'tag-indigo'}`}>
                {voiceData.tts_status === 'gemini_tts' ? 'Gemini Multi-Speaker TTS' : 'Browser 2-Voice Fallback'}
              </span>
              {!browserPlaying ? (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => playWithBrowserVoices(voiceData.lines)}
                >
                  <Volume2 size={14} color="#22d3ee" /> Read Dialogue Live
                </button>
              ) : (
                <button type="button" className="btn btn-sm" onClick={stopSpeech}>
                  <Square size={13} color="#ef4444" /> Stop
                </button>
              )}
            </div>
          )}
        </div>

        {voiceErr && <div className="banner banner-error" style={{ marginTop: 12, marginBottom: 0 }}>{voiceErr}</div>}

        {voiceData && (
          <div className="card-subtle" style={{ marginTop: 14, borderColor: 'rgba(99, 102, 241, 0.35)' }}>
            <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
              <strong className="small" style={{ color: '#c7d2fe' }}>{voiceData.title}</strong>
              <span className="xs dim">{voiceData.note}</span>
            </div>

            {voiceData.audio_base64 && (
              <audio
                ref={audioRef}
                controls
                style={{ width: '100%', marginBottom: 12 }}
                src={`data:${voiceData.audio_mime || 'audio/wav'};base64,${voiceData.audio_base64}`}
              />
            )}

            <div style={{ display: 'grid', gap: 8 }}>
              {voiceData.lines.map((line, i) => {
                const isBull = line.speaker === 'Bull';
                const isBear = line.speaker === 'Bear';
                const active = speakingIdx === i;
                return (
                  <div
                    key={i}
                    style={{
                      padding: '8px 11px',
                      borderRadius: 8,
                      border: active ? '1px solid var(--cyan)' : '1px solid var(--border)',
                      borderLeft: `3px solid ${isBull ? 'var(--green)' : isBear ? 'var(--red)' : 'var(--accent)'}`,
                      background: active ? 'rgba(34, 211, 238, 0.1)' : 'rgba(7, 11, 20, 0.55)',
                    }}
                  >
                    <span
                      className="mono xs"
                      style={{
                        fontWeight: 700,
                        color: isBull ? '#6ee7b7' : isBear ? '#fca5a5' : '#a5b4fc',
                        marginRight: 8,
                      }}
                    >
                      {line.speaker.toUpperCase()}:
                    </span>
                    <span className="small" style={{ color: '#e2e8f0' }}>{line.text}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>

      <div className="debate-grid">
        <div className="card" style={{ borderTop: '3px solid var(--green)' }}>
          <h3 className="section-title" style={{ color: '#6ee7b7' }}>
            <TrendingUp size={16} /> Bull Case (Optimist View)
          </h3>
          <div style={{ display: 'grid', gap: 12 }}>
            {debate.bull_points.map((p, i) => (
              <div key={i} className="card-subtle">
                <div style={{ fontWeight: 700, fontSize: '0.9rem', marginBottom: 4 }}>{p.headline}</div>
                <p className="small muted" style={{ margin: '0 0 6px', lineHeight: 1.5 }}>
                  {simpleMode ? p.simple_takeaway : p.evidence}
                </p>
                <span className="tag tag-green mono">{p.supporting_metric}</span>
              </div>
            ))}
          </div>

          <div className="card-subtle" style={{ marginTop: 14, borderColor: 'rgba(239,68,68,0.25)' }}>
            <div className="xs" style={{ fontWeight: 700, color: '#fca5a5', marginBottom: 6, display: 'flex', alignItems: 'center', gap: 5 }}>
              <ShieldAlert size={13} /> What Would Prove the Bull Wrong
            </div>
            <ul className="xs muted" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.6 }}>
              {debate.what_proves_bull_wrong.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>
        </div>

        <div className="card" style={{ borderTop: '3px solid var(--red)' }}>
          <h3 className="section-title" style={{ color: '#fca5a5' }}>
            <TrendingDown size={16} /> Bear Case (Skeptic View)
          </h3>
          <div style={{ display: 'grid', gap: 12 }}>
            {debate.bear_points.map((p, i) => (
              <div key={i} className="card-subtle">
                <div style={{ fontWeight: 700, fontSize: '0.9rem', marginBottom: 4 }}>{p.headline}</div>
                <p className="small muted" style={{ margin: '0 0 6px', lineHeight: 1.5 }}>
                  {simpleMode ? p.simple_takeaway : p.evidence}
                </p>
                <span className="tag tag-red mono">{p.supporting_metric}</span>
              </div>
            ))}
          </div>

          <div className="card-subtle" style={{ marginTop: 14, borderColor: 'rgba(16,185,129,0.25)' }}>
            <div className="xs" style={{ fontWeight: 700, color: '#6ee7b7', marginBottom: 6, display: 'flex', alignItems: 'center', gap: 5 }}>
              <ShieldAlert size={13} /> What Would Prove the Bear Wrong
            </div>
            <ul className="xs muted" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.6 }}>
              {debate.what_proves_bear_wrong.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
