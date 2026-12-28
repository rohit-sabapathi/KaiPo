import { useState, useRef, useEffect, useMemo } from 'react';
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
  MessageSquarePlus,
  Send,
  RotateCcw,
  ExternalLink,
  Code2,
  X,
  Download,
} from 'lucide-react';
import { askFiling, fetchDebateAudio } from '../api.js';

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
  const [nativePlaying, setNativePlaying] = useState(false);
  const [pausedAtSec, setPausedAtSec] = useState(0);

  // "Stop & Ask a Question" inline state (persists across Resume/Replay)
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

  // Convert large base64 WAV strings into a proper Blob URL for reliable audio playback in Chrome/Edge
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
    // Invalidate any in-flight SpeechSynthesis callbacks so stale onend/onerror cannot mutate state
    speechTokenRef.current += 1;
    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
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

    if (isPlaying) {
      stopPlayback({ preservePosition: true });
    }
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
    if (voiceData.audio_base64 && audioRef.current) {
      speechTokenRef.current += 1;
      if (window.speechSynthesis) window.speechSynthesis.cancel();
      setBrowserPlaying(false);
      if (pausedAtSec > 0 && pausedAtSec < (audioRef.current.duration || Infinity)) {
        audioRef.current.currentTime = pausedAtSec;
      }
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
    if (voiceData.audio_base64 && audioRef.current) {
      speechTokenRef.current += 1;
      if (window.speechSynthesis) window.speechSynthesis.cancel();
      setBrowserPlaying(false);
      audioRef.current.currentTime = 0;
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
      if (res.pipeline_trace?.length && onTraceAppend) {
        onTraceAppend(res.pipeline_trace);
      }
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
      if (res.pipeline_trace?.length && onTraceAppend) {
        onTraceAppend(res.pipeline_trace);
      }
      if (res.audio_base64) {
        setTimeout(() => {
          if (audioRef.current) {
            audioRef.current.muted = false;
            audioRef.current.volume = 1.0;
            audioRef.current.currentTime = 0;
            audioRef.current.play().catch(() => {
              // If autoplay is blocked by browser policy, user can press Play or Browser Voice
            });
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
      (pausedAtSec > 0.2 || (resumeTurnIdxRef.current > 0 && resumeTurnIdxRef.current < voiceData.turns.length))
  );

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

        <div className="row" style={{ marginTop: 14, justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={handlePlayCrossExam}
              disabled={voiceLoading || !analysisId}
            >
              {voiceLoading ? <Loader2 size={14} className="spin" /> : <Play size={14} />}
              {voiceData ? 'Regenerate Cross-Exam Audio' : 'Play Cross-Examination Audio'}
            </button>

            {isPlaying && (
              <button
                type="button"
                className="btn btn-sm"
                style={{
                  borderColor: 'rgba(34, 211, 238, 0.65)',
                  background: 'rgba(34, 211, 238, 0.14)',
                  color: '#67e8f9',
                }}
                onClick={() => handleStopAndAsk(null)}
              >
                <MessageSquarePlus size={14} /> Stop &amp; Ask a Question
              </button>
            )}

            {isPlaying && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => stopPlayback({ preservePosition: false })}
              >
                <Square size={13} color="#ef4444" /> Stop
              </button>
            )}

            {canResume && (
              <button type="button" className="btn btn-sm" onClick={handleResumeDebate}>
                <Play size={13} color="#10b981" /> Resume Debate
              </button>
            )}

            {voiceData?.turns?.length > 0 && !isPlaying && (
              <button type="button" className="btn btn-sm" onClick={handleReplayDebate}>
                <RotateCcw size={13} color="#a5b4fc" /> Replay Debate
              </button>
            )}
          </div>

          {voiceData && (
            <div className="row" style={{ gap: 8 }}>
              <span className={`tag ${voiceData.tts_status === 'gemini_tts' ? 'tag-green' : 'tag-indigo'}`}>
                {voiceData.tts_status === 'gemini_tts'
                  ? `Gemini Multi-Speaker TTS · ~${Math.round(voiceData.duration_estimate_sec || 0)}s`
                  : `Synchronized Script · ~${Math.round(voiceData.duration_estimate_sec || 0)}s`}
              </span>
              {!isPlaying && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => playWithBrowserVoices(voiceData.turns, 0)}
                >
                  <Volume2 size={14} color="#22d3ee" /> Browser Voice Readout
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

        {askOpen && (
          <div
            className="card-subtle"
            style={{
              marginTop: 14,
              borderColor: 'rgba(34, 211, 238, 0.45)',
              background: 'rgba(15, 23, 42, 0.85)',
            }}
          >
            <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
              <strong className="small" style={{ color: '#67e8f9', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <MessageSquarePlus size={14} /> Ask a Question About This Debate Moment
              </strong>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                style={{ padding: '2px 6px' }}
                onClick={() => setAskOpen(false)}
                title="Close question composer"
              >
                <X size={14} />
              </button>
            </div>

            {capturedTurn && (
              <div
                className="xs"
                style={{
                  padding: '7px 10px',
                  borderRadius: 6,
                  marginBottom: 10,
                  background: 'rgba(7, 11, 20, 0.7)',
                  borderLeft: `3px solid ${capturedTurn.speaker === 'Bull' ? 'var(--green)' : 'var(--red)'}`,
                  color: '#cbd5e1',
                }}
              >
                <div className="row" style={{ justifyContent: 'space-between', marginBottom: 2 }}>
                  <strong style={{ color: capturedTurn.speaker === 'Bull' ? '#6ee7b7' : '#fca5a5' }}>
                    {capturedTurn.role_label || capturedTurn.speaker} (Turn {(capturedTurn.turn_index ?? 0) + 1})
                  </strong>
                  {capturedTurn.cited_metric_or_card_id && (
                    <span className="tag tag-neutral mono" style={{ fontSize: '0.68rem' }}>
                      {capturedTurn.cited_metric_or_card_id}
                    </span>
                  )}
                </div>
                <em>&ldquo;{capturedTurn.text}&rdquo;</em>
              </div>
            )}

            <form onSubmit={handleSubmitDebateQuestion} className="row" style={{ flexWrap: 'nowrap', gap: 8 }}>
              <input
                ref={questionInputRef}
                className="input"
                placeholder="e.g. Is this charge cash or non-cash? Verify the exact number..."
                value={questionText}
                onChange={(e) => setQuestionText(e.target.value)}
                disabled={askLoading}
              />
              <button
                type="submit"
                className="btn btn-primary btn-sm"
                disabled={askLoading || !questionText.trim()}
              >
                {askLoading ? <Loader2 size={14} className="spin" /> : <Send size={14} />}
                Ask
              </button>
            </form>

            {askErr && (
              <div className="banner banner-error" style={{ marginTop: 10, marginBottom: 0 }}>
                {askErr}
              </div>
            )}
          </div>
        )}

        {debateQaList.length > 0 && (
          <div style={{ display: 'grid', gap: 10, marginTop: 14 }}>
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <span className="xs dim" style={{ fontWeight: 700 }}>
                MID-DEBATE Q&amp;A ({debateQaList.length})
              </span>
              {canResume && (
                <button type="button" className="btn btn-sm" onClick={handleResumeDebate}>
                  <Play size={12} color="#10b981" /> Resume Debate
                </button>
              )}
            </div>
            {debateQaList.map((entry) => (
              <div
                key={entry.id}
                className="card-subtle"
                style={{ borderColor: 'rgba(99, 102, 241, 0.35)' }}
              >
                <div className="row" style={{ justifyContent: 'space-between', marginBottom: 5 }}>
                  <strong className="small" style={{ color: '#e2e8f0' }}>Q: {entry.question}</strong>
                  <div className="row" style={{ gap: 5 }}>
                    {entry.turnContext && (
                      <span className="tag tag-neutral mono" style={{ fontSize: '0.68rem' }}>
                        Turn {(entry.turnContext.turn_index ?? 0) + 1} · {entry.turnContext.speaker}
                      </span>
                    )}
                    <span className="tag tag-indigo mono" style={{ fontSize: '0.68rem' }}>
                      {entry.answer.model} · {entry.answer.latency_ms}ms
                    </span>
                  </div>
                </div>
                <p className="small" style={{ margin: '0 0 8px', lineHeight: 1.55, color: '#cbd5e1' }}>
                  {simpleMode ? entry.answer.answer_simple : entry.answer.answer_analyst}
                </p>
                {entry.answer.python_output && (
                  <div className="formula-box" style={{ marginBottom: 8 }}>
                    <div className="xs" style={{ color: '#a5b4fc', marginBottom: 3, display: 'flex', alignItems: 'center', gap: 4 }}>
                      <Code2 size={12} /> Python Output
                    </div>
                    <pre style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{entry.answer.python_output}</pre>
                  </div>
                )}
                {entry.answer.sources?.length > 0 && (
                  <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                    {entry.answer.sources.map((src, sIdx) => (
                      <a
                        key={sIdx}
                        href={src.url}
                        target="_blank"
                        rel="noreferrer"
                        className="tag tag-neutral xs"
                        style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}
                      >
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
          <div className="card-subtle" style={{ marginTop: 14, borderColor: 'rgba(99, 102, 241, 0.35)' }}>
            <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8, gap: 8 }}>
              <strong className="small" style={{ color: '#c7d2fe' }}>{voiceData.title}</strong>
              <span className="xs dim">{voiceData.note}</span>
            </div>

            {audioBlobUrl && (
              <div style={{ marginBottom: 12 }}>
                <audio
                  key={audioBlobUrl}
                  ref={audioRef}
                  controls
                  preload="auto"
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
                  style={{ width: '100%' }}
                  src={audioBlobUrl}
                />
                <div className="row xs dim" style={{ justifyContent: 'space-between', marginTop: 6 }}>
                  <span>
                    Decoded via Blob audio (24 kHz mono WAV). If silent, check browser tab mute or try Browser Voice Readout.
                  </span>
                  <a
                    href={audioBlobUrl}
                    download={`kaipo-debate-${analysisId?.slice(0, 8) || 'audio'}.wav`}
                    className="btn btn-sm btn-ghost"
                    style={{ padding: '2px 8px', fontSize: '0.7rem' }}
                  >
                    <Download size={11} /> Download WAV
                  </a>
                </div>
              </div>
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
                    <div className="row" style={{ justifyContent: 'space-between', marginBottom: 3, gap: 6 }}>
                      <span
                        className="mono xs"
                        style={{
                          fontWeight: 700,
                          color: isBull ? '#6ee7b7' : '#fca5a5',
                        }}
                      >
                        {turn.role_label?.toUpperCase() || turn.speaker.toUpperCase()}
                      </span>
                      <div className="row" style={{ gap: 6 }}>
                        <span className="tag tag-neutral mono" style={{ fontSize: '0.68rem' }}>
                          {turn.cited_metric_or_card_id}
                        </span>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          style={{ padding: '2px 7px', fontSize: '0.68rem' }}
                          onClick={() => handleStopAndAsk(turn)}
                        >
                          <MessageSquarePlus size={11} /> Ask
                        </button>
                      </div>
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
