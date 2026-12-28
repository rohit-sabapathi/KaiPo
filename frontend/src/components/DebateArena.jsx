import { useEffect, useMemo, useRef, useState } from 'react';
import {
  Download,
  ExternalLink,
  Loader2,
  MessageSquarePlus,
  Play,
  RotateCcw,
  Send,
  Square,
  Volume2,
  X,
} from 'lucide-react';
import { askFiling, fetchDebateAudio } from '../api.js';

const EVASION_BADGE = {
  DIRECT_ANSWER: 'badge-good',
  METRIC_PIVOT: 'badge-warn',
  NON_ANSWER: 'badge-risk',
  VOCAL_HESITATION: 'badge-warn',
};

export default function DebateArena({
  analysisId,
  debate,
  voiceForensics,
  simpleMode,
  onTraceAppend,
}) {
  const [voiceLoading, setVoiceLoading] = useState(false);
  const [voiceData, setVoiceData] = useState(null);
  const [voiceErr, setVoiceErr] = useState('');
  const [activeTurnIdx, setActiveTurnIdx] = useState(-1);
  const [browserPlaying, setBrowserPlaying] = useState(false);
  const [nativePlaying, setNativePlaying] = useState(false);
  const [pausedAtSec, setPausedAtSec] = useState(0);

  const [askOpen, setAskOpen] = useState(false);
  const [capturedTurn, setCapturedTurn] = useState(null);
  const [questionText, setQuestionText] = useState('');
  const [askLoading, setAskLoading] = useState(false);
  const [askErr, setAskErr] = useState('');
  const [debateQaList, setDebateQaList] = useState([]);

  const audioRef = useRef(null);
  const speechTokenRef = useRef(0);
  const resumeTurnIdxRef = useRef(0);
  const questionInputRef = useRef(null);

  const audioBlobUrl = useMemo(() => {
    if (!voiceData?.audio_base64) return '';
    try {
      const bin = window.atob(voiceData.audio_base64);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i += 1) {
        bytes[i] = bin.charCodeAt(i);
      }
      const blob = new Blob([bytes], { type: voiceData.mime_type || 'audio/wav' });
      return URL.createObjectURL(blob);
    } catch {
      return `data:${voiceData.mime_type || 'audio/wav'};base64,${voiceData.audio_base64}`;
    }
  }, [voiceData?.audio_base64, voiceData?.mime_type]);

  useEffect(() => {
    return () => {
      if (audioBlobUrl && audioBlobUrl.startsWith('blob:')) {
        URL.revokeObjectURL(audioBlobUrl);
      }
    };
  }, [audioBlobUrl]);

  useEffect(() => {
    setVoiceData(null);
    setVoiceErr('');
    setActiveTurnIdx(-1);
    setBrowserPlaying(false);
    setNativePlaying(false);
    setPausedAtSec(0);
    setAskOpen(false);
    setCapturedTurn(null);
    setQuestionText('');
    setAskErr('');
    setDebateQaList([]);
    resumeTurnIdxRef.current = 0;
  }, [analysisId]);

  useEffect(() => {
    return () => {
      speechTokenRef.current += 1;
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    };
  }, []);

  const isPlaying = browserPlaying || nativePlaying;

  const stopPlayback = ({ preservePosition = false } = {}) => {
    speechTokenRef.current += 1;
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    if (audioRef.current) {
      if (preservePosition) {
        setPausedAtSec(audioRef.current.currentTime || 0);
      } else {
        audioRef.current.currentTime = 0;
        setPausedAtSec(0);
      }
      audioRef.current.pause();
    }
    setBrowserPlaying(false);
    setNativePlaying(false);
    if (!preservePosition) {
      setActiveTurnIdx(-1);
      resumeTurnIdxRef.current = 0;
    }
  };

  const playWithBrowserVoices = (turns, startIdx = 0) => {
    if (!window.speechSynthesis || !turns?.length) return;
    stopPlayback({ preservePosition: false });
    const myToken = speechTokenRef.current + 1;
    speechTokenRef.current = myToken;

    setBrowserPlaying(true);
    const voices = window.speechSynthesis.getVoices();
    const enVoices = voices.filter((v) => v.lang?.toLowerCase().startsWith('en'));
    const bullVoice = enVoices[0] || voices[0] || null;
    const bearVoice = enVoices[1] || enVoices[0] || voices[0] || null;

    let idx = Math.max(0, Math.min(startIdx, turns.length - 1));
    const next = () => {
      if (speechTokenRef.current !== myToken) return;
      if (idx >= turns.length) {
        setBrowserPlaying(false);
        setActiveTurnIdx(-1);
        resumeTurnIdxRef.current = 0;
        return;
      }
      const turn = turns[idx];
      resumeTurnIdxRef.current = idx;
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
        if (speechTokenRef.current !== myToken) return;
        idx += 1;
        next();
      };
      utter.onerror = () => {
        if (speechTokenRef.current !== myToken) return;
        setBrowserPlaying(false);
        setActiveTurnIdx(-1);
      };
      window.speechSynthesis.speak(utter);
    };
    next();
  };

  const handleStopAndAsk = (explicitTurn = null) => {
    const turns = voiceData?.turns || [];
    const targetIdx =
      explicitTurn !== null
        ? explicitTurn.turn_index ?? turns.findIndex((t) => t === explicitTurn)
        : activeTurnIdx >= 0
          ? activeTurnIdx
          : resumeTurnIdxRef.current >= 0
            ? resumeTurnIdxRef.current
            : 0;
    const turnObj = explicitTurn || turns[targetIdx] || null;

    if (isPlaying) stopPlayback({ preservePosition: true });
    if (turnObj) {
      resumeTurnIdxRef.current = Math.max(0, targetIdx);
      setActiveTurnIdx(targetIdx);
    }
    setCapturedTurn(turnObj);
    setAskErr('');
    setAskOpen(true);
    setTimeout(() => questionInputRef.current?.focus(), 60);
  };

  const handleResumeDebate = () => {
    if (!voiceData?.turns?.length) return;
    if (audioBlobUrl && audioRef.current) {
      speechTokenRef.current += 1;
      if (window.speechSynthesis) window.speechSynthesis.cancel();
      setBrowserPlaying(false);
      if (pausedAtSec > 0 && pausedAtSec < (audioRef.current.duration || Infinity)) {
        audioRef.current.currentTime = pausedAtSec;
      }
      audioRef.current.muted = false;
      audioRef.current.volume = 1.0;
      audioRef.current.play().catch(() => {
        playWithBrowserVoices(voiceData.turns, resumeTurnIdxRef.current);
      });
    } else {
      playWithBrowserVoices(voiceData.turns, resumeTurnIdxRef.current);
    }
  };

  const handleReplayDebate = () => {
    if (!voiceData?.turns?.length) return;
    setPausedAtSec(0);
    resumeTurnIdxRef.current = 0;
    if (audioBlobUrl && audioRef.current) {
      speechTokenRef.current += 1;
      if (window.speechSynthesis) window.speechSynthesis.cancel();
      setBrowserPlaying(false);
      audioRef.current.currentTime = 0;
      audioRef.current.muted = false;
      audioRef.current.volume = 1.0;
      audioRef.current.play().catch(() => {
        playWithBrowserVoices(voiceData.turns, 0);
      });
    } else {
      playWithBrowserVoices(voiceData.turns, 0);
    }
  };

  const handleSubmitDebateQuestion = async (e) => {
    e.preventDefault();
    const q = questionText.trim();
    if (!q || askLoading || !analysisId) return;

    setAskLoading(true);
    setAskErr('');
    try {
      const payload = {
        analysis_id: analysisId,
        question: q,
        use_cache: true,
        use_code_execution: true,
        use_search: false,
      };
      if (capturedTurn) {
        payload.debate_turn_index =
          typeof capturedTurn.turn_index === 'number' ? capturedTurn.turn_index : undefined;
        payload.debate_speaker = capturedTurn.role_label || capturedTurn.speaker;
        payload.debate_turn_text = capturedTurn.text;
        payload.debate_cited_ref = capturedTurn.cited_metric_or_card_id;
      }
      const res = await askFiling(payload);
      setDebateQaList((prev) => [
        {
          id: `${Date.now()}-${prev.length}`,
          question: q,
          turnContext: capturedTurn,
          answer: res,
        },
        ...prev,
      ]);
      setQuestionText('');
      if (res.pipeline_trace?.length && onTraceAppend) onTraceAppend(res.pipeline_trace);
    } catch (err) {
      setAskErr(err.message);
    } finally {
      setAskLoading(false);
    }
  };

  const handlePlayCrossExam = async () => {
    if (voiceLoading || !analysisId) return;
    stopPlayback({ preservePosition: false });
    setVoiceLoading(true);
    setVoiceErr('');
    try {
      const res = await fetchDebateAudio(analysisId);
      setVoiceData(res);
      if (res.pipeline_trace?.length && onTraceAppend) onTraceAppend(res.pipeline_trace);
      if (res.audio_base64) {
        setTimeout(() => {
          if (audioRef.current) {
            audioRef.current.muted = false;
            audioRef.current.volume = 1.0;
            audioRef.current.currentTime = 0;
            audioRef.current.play().catch(() => {});
          }
        }, 120);
      } else if (res.turns?.length) {
        playWithBrowserVoices(res.turns, 0);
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
      resumeTurnIdxRef.current = found;
    } else if (t >= turns[turns.length - 1].end_sec) {
      setActiveTurnIdx(turns.length - 1);
      resumeTurnIdxRef.current = turns.length - 1;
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
  const canResume = Boolean(
    voiceData?.turns?.length &&
      !isPlaying &&
      (pausedAtSec > 0.2 ||
        (resumeTurnIdxRef.current > 0 && resumeTurnIdxRef.current < voiceData.turns.length))
  );

  return (
    <div className="stack-lg">
      {hasVoiceForensics && (
        <section className="surface stack-md">
          <div className="row-between">
            <h2 className="section-title">Audio Forensics</h2>
            <span className="badge badge-good">Accent-Neutral Intra-Speaker Baseline</span>
          </div>

          {voiceForensics.summary_note && (
            <p className="small muted" style={{ margin: 0 }}>{voiceForensics.summary_note}</p>
          )}

          {voiceForensics.speaker_baselines?.length > 0 && (
            <div className="row">
              {voiceForensics.speaker_baselines.map((b, idx) => (
                <span key={idx} className="badge">{b}</span>
              ))}
            </div>
          )}

          <div className="stack-sm">
            {(voiceForensics.shifts || []).map((s, idx) => (
              <div key={idx} className="surface-tight">
                <div className="row-between" style={{ marginBottom: 6 }}>
                  <div className="row">
                    <span className="badge mono">{s.timestamp}</span>
                    <strong className="small">{s.speaker_role}</strong>
                    <span className={`badge ${EVASION_BADGE[s.evasion_type] || ''}`}>
                      {s.evasion_type.replace(/_/g, ' ')}
                    </span>
                  </div>
                  {s.contradicting_metric_id && (
                    <span className="badge badge-risk mono">vs {s.contradicting_metric_id}</span>
                  )}
                </div>
                <div className="xs secondary">Challenged: {s.metric_challenged}</div>
                <div className="quote-box">&ldquo;{s.verbatim_excerpt}&rdquo;</div>
                <div className="xs muted" style={{ marginTop: 6 }}>{s.baseline_vs_qa_shift}</div>
              </div>
            ))}
          </div>

          <div className="xs dim">{voiceForensics.limitation_note}</div>
        </section>
      )}

      {/* Arbiter Verdict + Audio Cross-Examination */}
      <section className="surface stack-md">
        <div className="row-between">
          <h2 className="section-title">Bull vs. Bear Verdict</h2>
          <div className="row mono xs">
            <span className="score-good">Bull {debate.bull_score ?? 'N/A'}</span>
            <span className="dim">/</span>
            <span className="score-risk">Bear {debate.bear_score ?? 'N/A'}</span>
          </div>
        </div>

        <div className="ratio-bar">
          <div style={{ width: `${bullPct}%`, background: 'var(--ink)' }} />
          <div style={{ width: `${bearPct}%`, background: 'var(--red)' }} />
        </div>

        <p className="small secondary" style={{ margin: 0, maxWidth: '72ch' }}>
          {simpleMode ? debate.verdict_simple : debate.verdict_analyst}
        </p>

        <div className="row-between">
          <div className="row">
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={handlePlayCrossExam}
              disabled={voiceLoading || !analysisId}
            >
              {voiceLoading ? <Loader2 size={13} className="spin" /> : <Play size={13} />}
              {voiceData ? 'Regenerate Audio' : 'Play Debate Audio'}
            </button>

            {isPlaying && (
              <>
                <button
                  type="button"
                  className="btn btn-accent btn-sm"
                  onClick={() => handleStopAndAsk(null)}
                >
                  <MessageSquarePlus size={13} /> Stop &amp; Ask
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => stopPlayback({ preservePosition: false })}
                >
                  <Square size={12} /> Stop
                </button>
              </>
            )}

            {canResume && (
              <button type="button" className="btn btn-sm" onClick={handleResumeDebate}>
                <Play size={12} /> Resume
              </button>
            )}

            {voiceData?.turns?.length > 0 && !isPlaying && (
              <button type="button" className="btn btn-sm" onClick={handleReplayDebate}>
                <RotateCcw size={12} /> Replay
              </button>
            )}
          </div>

          {voiceData && (
            <div className="row">
              <span className={`badge ${voiceData.tts_status === 'gemini_tts' ? 'badge-good' : ''}`}>
                {voiceData.tts_status === 'gemini_tts'
                  ? `TTS · ${Math.round(voiceData.duration_estimate_sec || 0)}s`
                  : `Script · ${Math.round(voiceData.duration_estimate_sec || 0)}s`}
              </span>
              {!isPlaying && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => playWithBrowserVoices(voiceData.turns, 0)}
                >
                  <Volume2 size={13} /> Browser Voice
                </button>
              )}
            </div>
          )}
        </div>

        {voiceErr && <div className="banner banner-risk">{voiceErr}</div>}

        {askOpen && (
          <div className="surface-inset stack-sm">
            <div className="row-between">
              <span className="eyebrow">Ask about this moment</span>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setAskOpen(false)}
                aria-label="Close question input"
              >
                <X size={13} />
              </button>
            </div>

            {capturedTurn && (
              <div className={`debate-turn ${capturedTurn.speaker === 'Bull' ? 'bull' : 'bear'}`}>
                <div className="row-between" style={{ marginBottom: 2 }}>
                  <strong className="xs">
                    {capturedTurn.role_label || capturedTurn.speaker} (Turn {(capturedTurn.turn_index ?? 0) + 1})
                  </strong>
                  {capturedTurn.cited_metric_or_card_id && (
                    <span className="badge mono">{capturedTurn.cited_metric_or_card_id}</span>
                  )}
                </div>
                <div className="xs muted" style={{ fontStyle: 'italic' }}>
                  &ldquo;{capturedTurn.text}&rdquo;
                </div>
              </div>
            )}

            <form onSubmit={handleSubmitDebateQuestion} className="lookup-bar">
              <input
                ref={questionInputRef}
                className="input"
                placeholder="Ask a follow-up question..."
                value={questionText}
                onChange={(e) => setQuestionText(e.target.value)}
                disabled={askLoading}
              />
              <button
                type="submit"
                className="btn btn-primary"
                disabled={askLoading || !questionText.trim()}
              >
                {askLoading ? <Loader2 size={13} className="spin" /> : <Send size={13} />}
                Ask
              </button>
            </form>

            {askErr && <div className="banner banner-risk">{askErr}</div>}
          </div>
        )}

        {debateQaList.length > 0 && (
          <div className="stack-sm">
            <div className="row-between">
              <span className="eyebrow">Mid-Debate Q&amp;A ({debateQaList.length})</span>
              {canResume && (
                <button type="button" className="btn btn-sm" onClick={handleResumeDebate}>
                  <Play size={12} /> Resume
                </button>
              )}
            </div>
            {debateQaList.map((entry) => (
              <div key={entry.id} className="surface-tight stack-sm">
                <div className="row-between">
                  <strong className="small">Q: {entry.question}</strong>
                  <div className="row">
                    {entry.turnContext && (
                      <span className="badge mono">
                        T{(entry.turnContext.turn_index ?? 0) + 1} · {entry.turnContext.speaker}
                      </span>
                    )}
                    <span className="badge mono">{entry.answer.latency_ms} ms</span>
                  </div>
                </div>
                <p className="small secondary" style={{ margin: 0 }}>
                  {simpleMode ? entry.answer.answer_simple : entry.answer.answer_analyst}
                </p>
                {entry.answer.python_output && (
                  <pre className="code-block">{entry.answer.python_output}</pre>
                )}
                {entry.answer.sources?.length > 0 && (
                  <div className="row">
                    {entry.answer.sources.map((src, sIdx) => (
                      <a key={sIdx} href={src.url} target="_blank" rel="noreferrer" className="badge">
                        {src.title} <ExternalLink size={10} />
                      </a>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {voiceData && (
          <div className="surface-inset stack-sm">
            <div className="row-between">
              <strong className="small">{voiceData.title}</strong>
              <span className="xs dim">{voiceData.note}</span>
            </div>

            {audioBlobUrl && (
              <div className="stack-sm">
                <audio
                  key={audioBlobUrl}
                  ref={audioRef}
                  controls
                  preload="auto"
                  className="audio-el"
                  onPlay={() => {
                    speechTokenRef.current += 1;
                    if (window.speechSynthesis) window.speechSynthesis.cancel();
                    setBrowserPlaying(false);
                    if (audioRef.current) {
                      audioRef.current.muted = false;
                      if (audioRef.current.volume === 0) audioRef.current.volume = 1.0;
                    }
                    setNativePlaying(true);
                  }}
                  onPause={() => {
                    setNativePlaying(false);
                    if (audioRef.current) setPausedAtSec(audioRef.current.currentTime || 0);
                  }}
                  onTimeUpdate={handleAudioTimeUpdate}
                  onEnded={() => {
                    setNativePlaying(false);
                    setPausedAtSec(0);
                    setActiveTurnIdx(-1);
                    resumeTurnIdxRef.current = 0;
                  }}
                  src={audioBlobUrl}
                />
                <div className="row-between">
                  <span className="xs dim">24 kHz mono WAV</span>
                  <a
                    href={audioBlobUrl}
                    download={`kaipo-debate-${analysisId?.slice(0, 8) || 'audio'}.wav`}
                    className="btn btn-sm"
                  >
                    <Download size={12} /> Download WAV
                  </a>
                </div>
              </div>
            )}

            <div className="stack-sm">
              {(voiceData.turns || []).map((turn, i) => {
                const isBull = turn.speaker === 'Bull';
                const active = activeTurnIdx === i;
                return (
                  <div
                    key={i}
                    className={`debate-turn ${isBull ? 'bull' : 'bear'} ${active ? 'active' : ''}`}
                  >
                    <div className="row-between" style={{ marginBottom: 4 }}>
                      <span className="eyebrow" style={{ color: isBull ? 'var(--ink)' : 'var(--red)' }}>
                        {turn.role_label || turn.speaker}
                      </span>
                      <div className="row">
                        <span className="badge mono">{turn.cited_metric_or_card_id}</span>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => handleStopAndAsk(turn)}
                        >
                          Ask
                        </button>
                      </div>
                    </div>
                    <div className="small">{turn.text}</div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </section>

      {/* Symmetric Bull vs. Bear Columns */}
      <div className="debate-grid">
        <section className="surface stack-md" style={{ borderTop: '4px solid var(--ink)' }}>
          <h3 className="section-title">Bull Case</h3>
          <div className="stack-sm">
            {debate.bull_points.map((p, i) => (
              <div key={i} className="surface-tight">
                <div className="small" style={{ fontWeight: 700, marginBottom: 4 }}>{p.headline}</div>
                <p className="xs muted" style={{ margin: '0 0 8px' }}>
                  {simpleMode ? p.simple_takeaway : p.evidence}
                </p>
                <div className="row">
                  <span className="badge badge-good mono">{p.supporting_metric}</span>
                  {p.citation_ref && <span className="badge mono">{p.citation_ref}</span>}
                </div>
              </div>
            ))}
          </div>

          <div className="surface-inset">
            <div className="eyebrow eyebrow-red" style={{ marginBottom: 6 }}>
              Falsifiers
            </div>
            <ul className="xs secondary" style={{ margin: 0, paddingLeft: 18 }}>
              {debate.what_proves_bull_wrong.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>
        </section>

        <section className="surface stack-md" style={{ borderTop: '4px solid var(--red)' }}>
          <h3 className="section-title red">Bear Case</h3>
          <div className="stack-sm">
            {debate.bear_points.map((p, i) => (
              <div key={i} className="surface-tight">
                <div className="small" style={{ fontWeight: 700, marginBottom: 4 }}>{p.headline}</div>
                <p className="xs muted" style={{ margin: '0 0 8px' }}>
                  {simpleMode ? p.simple_takeaway : p.evidence}
                </p>
                <div className="row">
                  <span className="badge badge-risk mono">{p.supporting_metric}</span>
                  {p.citation_ref && <span className="badge mono">{p.citation_ref}</span>}
                </div>
              </div>
            ))}
          </div>

          <div className="surface-inset">
            <div className="eyebrow" style={{ marginBottom: 6 }}>
              Falsifiers
            </div>
            <ul className="xs secondary" style={{ margin: 0, paddingLeft: 18 }}>
              {debate.what_proves_bear_wrong.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>
        </section>
      </div>
    </div>
  );
}
