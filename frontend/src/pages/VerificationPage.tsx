import React, { useEffect, useState } from 'react';
import { ShieldCheck, AlertTriangle, Scale, CheckCircle2, FileCheck2 } from 'lucide-react';
import { api } from '../api';
import { Dispute, SkillEvidence, UserProfile } from '../types';

interface VerificationPageProps {
  activeUserId: string;
  onProfileMutated: () => void;
}

export const VerificationPage: React.FC<VerificationPageProps> = ({ activeUserId, onProfileMutated }) => {
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [evidence, setEvidence] = useState<SkillEvidence[]>([]);
  const [disputes, setDisputes] = useState<Dispute[]>([]);
  const [form, setForm] = useState({
    user_id: activeUserId,
    skill_name: 'Python',
    title: 'Distributed Task Scheduler PR #42',
    artifact_url: 'https://github.com/cohertia/demo-pr-42',
    is_non_coding: false,
    commit_count: 18,
    lines_changed: 720,
    pr_reviews_given: 4,
    test_coverage_pct: 82,
    burst_commit_ratio: 0.14,
    boilerplate_similarity: 0.10,
    doc_quality_score: 0.88,
    assessment_score: 90,
  });
  const [lastResult, setLastResult] = useState<any>(null);
  const [disputeReason, setDisputeReason] = useState('');
  const [resolveNotes, setResolveNotes] = useState('Verified alternative feature branch & PR tests; score adjusted fairly.');

  const load = async () => {
    const [u, ev, dsp] = await Promise.all([api.listUsers(), api.listEvidence(), api.listDisputes()]);
    setUsers(u);
    setEvidence(ev);
    setDisputes(dsp);
  };

  useEffect(() => {
    load().catch(console.error);
  }, []);

  useEffect(() => {
    setForm((f) => ({ ...f, user_id: activeUserId }));
  }, [activeUserId]);

  const runAnalysis = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await api.analyzeVerification(form);
    setLastResult(res);
    await load();
    onProfileMutated();
  };

  const loadPreset = (preset: 'clean_code' | 'commit_spam' | 'non_coding') => {
    if (preset === 'clean_code') {
      setForm({
        ...form,
        skill_name: 'FastAPI',
        title: 'Modular Rate Limiter & Pytest Suite',
        is_non_coding: false,
        commit_count: 16,
        lines_changed: 640,
        pr_reviews_given: 4,
        test_coverage_pct: 85,
        burst_commit_ratio: 0.12,
        boilerplate_similarity: 0.08,
        doc_quality_score: 0.9,
        assessment_score: 92,
      });
    } else if (preset === 'commit_spam') {
      setForm({
        ...form,
        skill_name: 'React',
        title: 'Suspected Micro-Commit Inflation Repo',
        is_non_coding: false,
        commit_count: 78,
        lines_changed: 190,
        pr_reviews_given: 0,
        test_coverage_pct: 8,
        burst_commit_ratio: 0.84,
        boilerplate_similarity: 0.69,
        doc_quality_score: 0.25,
        assessment_score: 48,
      });
    } else {
      setForm({
        ...form,
        skill_name: 'UX Research',
        title: '12-User Accessibility Study & Figma Prototype',
        is_non_coding: true,
        commit_count: 0,
        lines_changed: 0,
        pr_reviews_given: 4,
        test_coverage_pct: 0,
        burst_commit_ratio: 0,
        boilerplate_similarity: 0.05,
        doc_quality_score: 0.94,
        assessment_score: 91,
      });
    }
  };

  const openDispute = async (ev: SkillEvidence) => {
    const reason = disputeReason.trim() || 'Automated flag missed substantive contributions in secondary branch.';
    await api.createDispute({
      evidence_id: ev.id,
      user_id: ev.user_id,
      reason,
      supporting_context: 'Submitted via Cohertia Transparency Center for human moderator review.',
    });
    setDisputeReason('');
    await load();
  };

  const resolveDispute = async (dsp: Dispute, resolution: 'upheld_verified' | 'adjusted_score' | 'confirmed_flag') => {
    await api.resolveDispute(dsp.id, {
      resolution,
      reviewer_notes: resolveNotes,
      new_quality_score: resolution === 'confirmed_flag' ? dsp.quality_score : 4.1,
      new_confidence: resolution === 'confirmed_flag' ? 0.35 : 0.84,
    });
    await load();
    onProfileMutated();
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, marginBottom: 14 }}>
          <div>
            <h2 style={{ fontSize: 22 }}>Automated Skill, Contribution &amp; Anti-Fraud Verification</h2>
            <p style={{ color: 'var(--text-muted)', fontSize: 13.5, margin: '4px 0 0' }}>
              Evaluates code quality, PR reviews, test coverage, and non-coding deliverables while flagging commit-spam &amp; plagiarism.
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button className="btn btn-sm" onClick={() => loadPreset('clean_code')}>Preset: Clean Engineering</button>
            <button className="btn btn-sm btn-danger" onClick={() => loadPreset('commit_spam')}>Preset: Commit Spam Fraud</button>
            <button className="btn btn-sm btn-accent" onClick={() => loadPreset('non_coding')}>Preset: Non-Coding Parity</button>
          </div>
        </div>

        <form onSubmit={runAnalysis} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="grid-4">
            <div>
              <label className="field-label">Builder</label>
              <select value={form.user_id} onChange={(e) => setForm({ ...form, user_id: e.target.value })}>
                {users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
              </select>
            </div>
            <div>
              <label className="field-label">Skill Name</label>
              <input value={form.skill_name} onChange={(e) => setForm({ ...form, skill_name: e.target.value })} />
            </div>
            <div>
              <label className="field-label">Contribution Title</label>
              <input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
            </div>
            <div>
              <label className="field-label">Contribution Mode</label>
              <select value={form.is_non_coding ? 'non_coding' : 'coding'} onChange={(e) => setForm({ ...form, is_non_coding: e.target.value === 'non_coding' })}>
                <option value="coding">Engineering / GitHub Repo</option>
                <option value="non_coding">Non-Coding (UX / Product / Docs)</option>
              </select>
            </div>
          </div>

          <div className="grid-4">
            <div><label className="field-label">Commits (ignored as raw merit)</label><input type="number" value={form.commit_count} onChange={(e) => setForm({ ...form, commit_count: Number(e.target.value) })} /></div>
            <div><label className="field-label">Substantive Lines Changed</label><input type="number" value={form.lines_changed} onChange={(e) => setForm({ ...form, lines_changed: Number(e.target.value) })} /></div>
            <div><label className="field-label">Test Coverage %</label><input type="number" value={form.test_coverage_pct} onChange={(e) => setForm({ ...form, test_coverage_pct: Number(e.target.value) })} /></div>
            <div><label className="field-label">Boilerplate / Plagiarism Ratio (0-1)</label><input type="number" step="0.05" min="0" max="1" value={form.boilerplate_similarity} onChange={(e) => setForm({ ...form, boilerplate_similarity: Number(e.target.value) })} /></div>
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <div style={{ display: 'flex', gap: 16, fontSize: 12.5, color: 'var(--text-muted)' }}>
              <span>Burst Commit Ratio: <strong>{form.burst_commit_ratio}</strong></span>
              <span>Doc Quality: <strong>{form.doc_quality_score}</strong></span>
              <span>PR/Peer Reviews: <strong>{form.pr_reviews_given}</strong></span>
            </div>
            <button className="btn btn-primary" type="submit">
              <ShieldCheck size={15} /> Run Evidence Verification Engine
            </button>
          </div>
        </form>

        {lastResult && (
          <div className="card-subtle" style={{ marginTop: 14, borderColor: lastResult.status === 'flagged' ? 'rgba(239,68,68,0.5)' : 'rgba(16,185,129,0.5)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
              <strong>Result for {lastResult.skill_name}</strong>
              <span className={`badge ${lastResult.status === 'verified' ? 'badge-verified' : 'badge-danger'}`}>
                {lastResult.status.toUpperCase()} · Score {lastResult.quality_score}/5 · Confidence {Math.round(lastResult.confidence * 100)}%
              </span>
            </div>
            {lastResult.anomaly_flags.length > 0 ? (
              lastResult.anomaly_flags.map((f: any) => (
                <div key={f.code} style={{ color: '#fca5a5', fontSize: 12.5, marginTop: 4 }}>
                  <AlertTriangle size={13} style={{ verticalAlign: -2 }} /> <strong>{f.code}</strong> ({f.severity}): {f.detail}
                </div>
              ))
            ) : (
              <div style={{ color: '#6ee7b7', fontSize: 12.5 }}>
                <CheckCircle2 size={13} style={{ verticalAlign: -2 }} /> No anomalies detected. Builder&apos;s dynamic profile automatically updated.
              </div>
            )}
          </div>
        )}
      </div>

      {/* Human Review Dispute Queue */}
      <div className="card">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <Scale size={18} color="#f59e0b" />
          <h3>Human Review Queue for Disputed Assessments</h3>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {disputes.map((d) => (
            <div key={d.id} className="card-subtle">
              <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, marginBottom: 6 }}>
                <div>
                  <strong>{d.user_name}</strong> · {d.skill_name} ({d.evidence_title})
                </div>
                <span className={`badge ${d.status === 'resolved' ? 'badge-verified' : 'badge-warn'}`}>
                  {d.status} {d.resolution ? `(${d.resolution})` : ''}
                </span>
              </div>
              <div style={{ fontSize: 13, marginBottom: 4 }}><strong>Contested Reason:</strong> {d.reason}</div>
              <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginBottom: 8 }}><strong>Context:</strong> {d.supporting_context}</div>
              {d.status === 'pending_review' ? (
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                  <input style={{ flex: 1, minWidth: 220 }} value={resolveNotes} onChange={(e) => setResolveNotes(e.target.value)} />
                  <button className="btn btn-accent btn-sm" onClick={() => resolveDispute(d, 'adjusted_score')}>Approve &amp; Adjust Score</button>
                  <button className="btn btn-primary btn-sm" onClick={() => resolveDispute(d, 'upheld_verified')}>Mark Verified</button>
                  <button className="btn btn-danger btn-sm" onClick={() => resolveDispute(d, 'confirmed_flag')}>Confirm Fraud Flag</button>
                </div>
              ) : (
                <div style={{ fontSize: 12.5, color: '#6ee7b7' }}>Reviewer Notes: {d.reviewer_notes}</div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* All Evidence Ledger */}
      <div className="card">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <FileCheck2 size={18} color="#818cf8" />
          <h3>Evidence Ledger ({evidence.length} Artifacts)</h3>
        </div>
        <div className="grid-2">
          {evidence.map((ev) => (
            <div key={ev.id} className="card-subtle">
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginBottom: 5 }}>
                <span><strong>{ev.user_name}</strong> · <span className="badge badge-primary">{ev.skill_name}</span></span>
                <span className={`badge ${ev.status === 'verified' ? 'badge-verified' : 'badge-danger'}`}>
                  {ev.status} · {ev.quality_score}/5 ({Math.round(ev.confidence * 100)}%)
                </span>
              </div>
              <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 3 }}>
                {ev.title} {ev.is_non_coding && <span className="badge badge-cyan">Non-Coding</span>}
              </div>
              <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginBottom: 6 }}>{ev.description}</div>
              {ev.anomaly_flags?.length > 0 && (
                <div style={{ fontSize: 12, color: '#fca5a5', marginBottom: 6 }}>
                  Flags: {ev.anomaly_flags.map((f) => f.code).join(', ')}
                </div>
              )}
              {ev.status === 'flagged' && (
                <button className="btn btn-sm" onClick={() => openDispute(ev)}>Contest via Human Review</button>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
