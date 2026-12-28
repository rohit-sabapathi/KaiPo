export function buildKaiPoMemoMarkdown(analysis, simpleMode = false) {
  const lines = [];
  lines.push(`# KaiPo Forensic Memo — ${analysis.company_name} (${analysis.ticker})`);
  lines.push('');
  lines.push(`- **Market:** ${analysis.market === 'IN' ? 'India (NSE/BSE)' : 'US (SEC)'} · **Currency:** ${analysis.currency}`);
  lines.push(`- **Period:** ${analysis.period}`);
  lines.push(`- **KaiPo Score:** **${analysis.kaipo_score}/100** (${analysis.verdict_label})`);
  lines.push(`- **Generated:** ${new Date(analysis.generated_at).toLocaleString()}`);
  if (analysis.is_fallback_snapshot) {
    lines.push(`- **Source Note:** Served from verified offline fallback snapshot.`);
  }
  lines.push('');
  lines.push(`## Executive Verdict`);
  lines.push(`**${simpleMode ? analysis.headline_simple : analysis.headline_analyst}**`);
  lines.push('');
  lines.push(simpleMode ? analysis.executive_summary_simple : analysis.executive_summary_analyst);
  lines.push('');

  if (analysis.python_checks?.length) {
    lines.push(`## Deterministic Python Forensic Checks (${analysis.python_checks.length})`);
    for (const c of analysis.python_checks) {
      lines.push(`- **[${c.severity.toUpperCase()}] ${c.title}** — \`${c.metric_summary}\``);
      lines.push(`  - ${simpleMode ? c.simple_note : c.analyst_note}`);
      lines.push(`  - Formula: \`${c.formula}\``);
    }
    lines.push('');
  }

  if (analysis.metrics?.length) {
    lines.push(`## Verified Financial Metrics`);
    lines.push(`| Metric | Current | Prior | Change | Unit | Source |`);
    lines.push(`| :--- | ---: | ---: | ---: | :--- | :--- |`);
    for (const m of analysis.metrics) {
      const chg =
        m.delta_pct !== null && m.delta_pct !== undefined
          ? `${m.delta_pct > 0 ? '+' : ''}${m.delta_pct.toFixed(1)}${m.unit === '%' || m.key.endsWith('_pct') ? ' pp' : '%'}`
          : 'N/A';
      lines.push(
        `| ${m.label} | ${m.current_value ?? 'N/A'} | ${m.prior_value ?? 'N/A'} | ${chg} | ${m.unit} | ${m.source_section} |`
      );
    }
    lines.push('');
  }

  if (analysis.flags?.length) {
    lines.push(`## Claim vs. Reality Receipt Cards`);
    for (const f of analysis.flags) {
      lines.push(`### [${f.severity.toUpperCase()}] ${f.title} *(Confidence: ${f.confidence})*`);
      lines.push(`- **Management Claim (${f.claim_location}):** "${f.claim_quote}"`);
      lines.push(`- **Verified Reality:** ${f.reality_summary}`);
      if (f.python_formula_used) lines.push(`- **Formula:** \`${f.python_formula_used}\``);
      lines.push(`- **Analysis:** ${simpleMode ? f.simple_explanation : f.analyst_explanation}`);
      lines.push(`- **Limitation:** ${f.limitation_note}`);
      lines.push('');
    }
  }

  if (analysis.hedging_scorecard) {
    const hs = analysis.hedging_scorecard;
    lines.push(`## Speaker Hedging & Q&A Evasion Scorecard`);
    lines.push(`- **Overall Hedging Score:** ${hs.overall_hedging_score}/100 (${hs.risk_label})`);
    if (hs.ceo_cfo_tone_gap) lines.push(`- **CEO vs. CFO Tone Gap:** ${hs.ceo_cfo_tone_gap}`);
    lines.push(`- ${simpleMode ? hs.simple_summary : hs.analyst_summary}`);
    lines.push('');
  }

  if (analysis.debate) {
    const d = analysis.debate;
    lines.push(`## Bull vs. Bear Grounded Debate`);
    lines.push(`**Bull Score:** ${d.bull_score}/100 vs. **Bear Score:** ${d.bear_score}/100`);
    lines.push('');
    lines.push(simpleMode ? d.verdict_simple : d.verdict_analyst);
    lines.push('');
    lines.push(`### Bull Case`);
    for (const p of d.bull_points || []) {
      lines.push(`- **${p.headline}** (\`${p.supporting_metric}\`): ${simpleMode ? p.simple_takeaway : p.evidence}`);
    }
    lines.push('');
    lines.push(`### Bear Case`);
    for (const p of d.bear_points || []) {
      lines.push(`- **${p.headline}** (\`${p.supporting_metric}\`): ${simpleMode ? p.simple_takeaway : p.evidence}`);
    }
    lines.push('');
  }

  if (analysis.promise_audit?.length) {
    lines.push(`## Promise Tracker`);
    for (const p of analysis.promise_audit) {
      lines.push(`- **[${p.status.toUpperCase()}]** "${p.promise}" (${p.source_quarter}) — ${simpleMode ? p.simple_explanation : p.evidence}`);
    }
    lines.push('');
  }

  if (analysis.grounding?.sources?.length) {
    lines.push(`## Web Grounding Sources`);
    for (const s of analysis.grounding.sources) {
      lines.push(`- [${s.title}](${s.url})`);
    }
    lines.push('');
  }

  lines.push(`## Data Limitations & Disclaimer`);
  for (const l of analysis.data_limitations || []) {
    lines.push(`- ${l}`);
  }
  lines.push('');
  lines.push(`> ${analysis.disclaimer}`);

  return lines.join('\n');
}

export function downloadKaiPoMemo(analysis, simpleMode = false) {
  const md = buildKaiPoMemoMarkdown(analysis, simpleMode);
  const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  const safeTicker = (analysis.ticker || 'filing').replace(/[^a-zA-Z0-9_-]/g, '_');
  a.href = url;
  a.download = `KaiPo_Memo_${safeTicker}.md`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
