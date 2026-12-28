import { useState, useRef, useEffect } from 'react';
import {
  Scale,
  TrendingUp,
  TrendingDown,
  ShieldAlert,
  Volume2,
  Square,
  Loader2,
  Play,
  Mic,
  Link2,
  ShieldCheck,
} from 'lucide-react';
import { fetchDebateAudio } from '../api.js';

const EVASION_TAG = {
  DIRECT_ANSWER: 'tag-green',
  METRIC_PIVOT: 'tag-amber',
  NON_ANSWER: 'tag-red',
  VOCAL_HESITATION: 'tag-amber',
};

export default function DebateArena({ analysisId, debate, voiceForensics, simpleMode, onTraceAppend }) {
  const [voiceLoading, setVoiceLoading] = useState(false);
  const [voiceData, setVoiceData] = useState(null);
  const [voiceErr, setVoiceErr] = useState('');
  const [activeTurnIdx, setActiveTurnIdx] = useState(-1);
  const [browserPlaying, setBrowserPlaying] = useState(false);
  const audioRef = useRef(null);

  useEffect(() => {
    return () => {
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    };
  }, []);

  const stopPlayback = () => {
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }
    setBrowserPlaying(false);
    setActiveTurnIdx(-1);
  };

  const playWithBrowserVoices = (turns) => {
    if (!window.speechSynthesis || !turns?.length) return;
    stopPlayback();
    setBrowserPlaying(true);
    const voices = window.speechSynthesis.getVoices();
    const enVoices = voices.filter((v) => v.lang?.toLowerCase().startsWith('en'));
    const bullVoice = enVoices[0] || voices[0] || null;
    const bearVoice = enVoices[1] || enVoices[0] || voices[0] || null;

    let idx = 0;
    const next = () => {
      if (idx >= turns.length) {
        setBrowserPlaying(false);
        setActiveTurnIdx(-1);
        return;
      }
      const turn = turns[idx];
      setActiveTurnIdx(idx);
      const utter = new SpeechSynthesisUtterance(turn.text);
      utter.rate = 1.04;
      if (turn.speaker === 'Bull') {
        if (bullVoice) utter.voice = bullVoice;
        utter.pitch = 1.06;
      } else {
        if (bearVoice) utter.voice = bearVoice;
        utter.pitch = 0.9;
      }
      utter.onend = () => {
        idx += 1;
        next();
      };
      utter.onerror = () => {
        setBrowserPlaying(false);
        setActiveTurnIdx(-1);
      };
      window.speechSynthesis.speak(utter);
    };
    next();
  };

  const handlePlayCrossExam = async () => {
    if (voiceLoading || !analysisId) return;
    stopPlayback();
    setVoiceLoading(true);
    setVoiceErr('');
    try {
      const res = await fetchDebateAudio(analysisId);
      setVoiceData(res);
      if (res.pipeline_trace?.length && onTraceAppend) {
        onTraceAppend(res.pipeline_trace);
      }
      if (res.audio_base64) {
        setTimeout(() => {
          if (audioRef.current) {
            audioRef.current.play().catch(() => {});
          }
        }, 120);
      } else if (res.turns?.length) {
        playWithBrowserVoices(res.turns);
      }
    } catch (e) {
      setVoiceErr(e.message);
    } finally {
      setVoiceLoading(false);
    }
  };

  const handleAudioTimeUpdate = () => {
    const el = audioRef.current;
    const turns = voiceData?.turns || [];
    if (!el || !turns.length) return;
    const t = el.currentTime;
    const found = turns.findIndex((turn) => t >= turn.start_sec && t < turn.end_sec);
    if (found !== -1) {
      setActiveTurnIdx(found);
    } else if (t >= turns[turns.length - 1].end_sec) {
      setActiveTurnIdx(turns.length - 1);
    }
  };

  const hasScores =
    debate.bull_score !== null &&
    debate.bull_score !== undefined &&
    debate.bear_score !== null &&
    debate.bear_score !== undefined;
  const total = hasScores ? Math.max(1, debate.bull_score + debate.bear_score) : 1;
  const bullPct = hasScores ? Math.round((debate.bull_score / total) * 100) : 50;
  const bearPct = hasScores ? 100 - bullPct : 50;

  const hasVoiceForensics =
    voiceForensics && (voiceForensics.audio_analyzed || voiceForensics.shifts?.length > 0);

  return (
    <div>
      {hasVoiceForensics && (
        <div className="card" style={{ marginBottom: 18, borderColor: 'rgba(34, 211, 238, 0.35)' }}>
          <div className="row" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
            <h3 className="section-title" style={{ margin: 0 }}>
              <Mic size={16} color="#22d3ee" />
              Acoustic &amp; Q&amp;A Evasion Timeline
            </h3>
            <span className="tag tag-green">
              <ShieldCheck size={12} /> Accent-Neutral Intra-Speaker Baseline
            </span>
          </div>

          {voiceForensics.summary_note && (
            <p className="small muted" style={{ margin: '0 0 10px', lineHeight: 1.55 }}>
              {voiceForensics.summary_note}
            </p>
          )}

          {voiceForensics.speaker_baselines?.length > 0 && (
            <div className="row" style={{ marginBottom: 10, gap: 6 }}>
              <span className="xs dim">Opening Baselines:</span>
              {voiceForensics.speaker_baselines.map((b, idx) => (
                <span key={idx} className="tag tag-neutral xs">{b}</span>
              ))}
            </div>
          )}

          <div style={{ display: 'grid', gap: 10 }}>
            {(voiceForensics.shifts || []).map((s, idx) => (
              <div key={idx} className="card-subtle">
                <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
                  <div className="row" style={{ gap: 8 }}>
                    <span className="tag tag-indigo mono">{s.timestamp}</span>
                    <strong className="small">{s.speaker_role}</strong>
                    <span className={`tag ${EVASION_TAG[s.evasion_type] || 'tag-neutral'}`}>
                      {s.evasion_type.replace(/_/g, ' ')}
                    </span>
                  </div>
                  {s.contradicting_metric_id && (
                    <span className="tag tag-red mono">vs {s.contradicting_metric_id}</span>
                  )}
                </div>
                <div className="xs" style={{ color: '#c7d2fe', marginBottom: 4 }}>
                  <strong>Challenged:</strong> {s.metric_challenged}
                </div>
                <div className="small" style={{ color: '#e2e8f0', fontStyle: 'italic', marginBottom: 5 }}>
                  &ldquo;{s.verbatim_excerpt}&rdquo;
                </div>
                <div className="xs muted">
                  <strong>Intra-Speaker Shift:</strong> {s.baseline_vs_qa_shift}
                </div>
              </div>
            ))}
          </div>

          <div className="xs dim" style={{ marginTop: 10 }}>
            {voiceForensics.limitation_note}
          </div>
        </div>
      )}

      <div className="card" style={{ marginBottom: 18 }}>
        <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6 }}>
          <h3 className="section-title" style={{ margin: 0 }}>
            <Scale size={16} color="#a5b4fc" />
            Grounded Bull vs. Bear Arbiter Verdict
          </h3>
          <div className="row mono xs">
            <span style={{ color: '#6ee7b7' }}>BULL {debate.bull_score ?? 'N/A'}/100</span>
            <span className="dim">vs</span>
            <span style={{ color: '#fca5a5' }}>BEAR {debate.bear_score ?? 'N/A'}/100</span>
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
            onClick={handlePlayCrossExam}
            disabled={voiceLoading || !analysisId}
          >
            {voiceLoading ? <Loader2 size={14} className="spin" /> : <Play size={14} />}
            {voiceData ? 'Replay / Regenerate Cross-Exam Audio' : 'Play Cross-Examination Audio'}
          </button>
          {voiceData && (
            <div className="row">
              <span className={`tag ${voiceData.tts_status === 'gemini_tts' ? 'tag-green' : 'tag-indigo'}`}>
                {voiceData.tts_status === 'gemini_tts'
                  ? `Gemini Multi-Speaker TTS · ~${Math.round(voiceData.duration_estimate_sec || 0)}s`
                  : `Synchronized Script · ~${Math.round(voiceData.duration_estimate_sec || 0)}s`}
              </span>
              {!browserPlaying ? (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => playWithBrowserVoices(voiceData.turns)}
                >
                  <Volume2 size={14} color="#22d3ee" /> Browser Voice Readout
                </button>
              ) : (
                <button type="button" className="btn btn-sm" onClick={stopPlayback}>
                  <Square size={13} color="#ef4444" /> Stop
                </button>
              )}
            </div>
          )}
        </div>

        {voiceErr && (
          <div className="banner banner-error" style={{ marginTop: 12, marginBottom: 0 }}>
            {voiceErr}
          </div>
        )}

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
                onTimeUpdate={handleAudioTimeUpdate}
                onEnded={() => setActiveTurnIdx(-1)}
                style={{ width: '100%', marginBottom: 12 }}
                src={`data:${voiceData.mime_type || 'audio/wav'};base64,${voiceData.audio_base64}`}
              />
            )}

            <div style={{ display: 'grid', gap: 8 }}>
              {(voiceData.turns || []).map((turn, i) => {
                const isBull = turn.speaker === 'Bull';
                const active = activeTurnIdx === i;
                return (
                  <div
                    key={i}
                    style={{
                      padding: '9px 12px',
                      borderRadius: 8,
                      border: active ? '1px solid var(--cyan)' : '1px solid var(--border)',
                      borderLeft: `3px solid ${isBull ? 'var(--green)' : 'var(--red)'}`,
                      background: active ? 'rgba(34, 211, 238, 0.12)' : 'rgba(7, 11, 20, 0.55)',
                      transition: 'all 0.2s ease',
                    }}
                  >
                    <div className="row" style={{ justifyContent: 'space-between', marginBottom: 3 }}>
                      <span
                        className="mono xs"
                        style={{
                          fontWeight: 700,
                          color: isBull ? '#6ee7b7' : '#fca5a5',
                        }}
                      >
                        {turn.role_label?.toUpperCase() || turn.speaker.toUpperCase()}
                      </span>
                      <span className="tag tag-neutral mono" style={{ fontSize: '0.68rem' }}>
                        {turn.cited_metric_or_card_id}
                      </span>
                    </div>
                    <span className="small" style={{ color: '#e2e8f0' }}>{turn.text}</span>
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
                <div className="row" style={{ gap: 6 }}>
                  <span className="tag tag-green mono">{p.supporting_metric}</span>
                  {p.citation_ref && (
                    <span className="tag tag-neutral mono xs">
                      <Link2 size={10} /> {p.citation_ref}
                    </span>
                  )}
                </div>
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
                <div className="row" style={{ gap: 6 }}>
                  <span className="tag tag-red mono">{p.supporting_metric}</span>
                  {p.citation_ref && (
                    <span className="tag tag-neutral mono xs">
                      <Link2 size={10} /> {p.citation_ref}
                    </span>
                  )}
                </div>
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
