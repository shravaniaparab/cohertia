import React, { useEffect, useState } from 'react';
import { ShieldCheck, Users, Trophy, Briefcase, Sparkles, Scale, ArrowRight, Activity } from 'lucide-react';
import { api } from '../api';

interface OverviewPageProps {
  onNavigate: (tab: string) => void;
  activeUserName: string;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ onNavigate, activeUserName }) => {
  const [gov, setGov] = useState<any>(null);

  useEffect(() => {
    api.getGovernanceOverview().then(setGov).catch(console.error);
  }, []);

  const m = gov?.metrics || {};

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
      <div
        className="card"
        style={{
          background:
            'linear-gradient(125deg, rgba(99,102,241,0.20) 0%, rgba(16,185,129,0.12) 55%, rgba(19,28,46,0.95) 100%)',
          borderColor: 'rgba(129,140,248,0.35)',
          padding: 28,
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 20, flexWrap: 'wrap', alignItems: 'center' }}>
          <div style={{ maxWidth: 740 }}>
            <div className="badge badge-primary" style={{ marginBottom: 12 }}>
              <Sparkles size={13} /> Evidence-First Talent & Team Ecosystem
            </div>
            <h1 style={{ fontSize: 30, lineHeight: 1.18, marginBottom: 10 }}>
              Find your team. Build something real. Prove your abilities. Get hired — individually or together.
            </h1>
            <p style={{ color: 'var(--text-muted)', fontSize: 15, lineHeight: 1.6, margin: 0 }}>
              Welcome back, <strong style={{ color: 'var(--text)' }}>{activeUserName}</strong>. Cohertia replaces
              resume-keyword guessing with AI-formed complementary teams, automated multi-signal skill verification,
              and consent-gated whole-team recruitment.
            </p>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, minWidth: 220 }}>
            <button className="btn btn-primary" onClick={() => onNavigate('formation')}>
              <Users size={16} /> Launch AI Team Formation <ArrowRight size={15} />
            </button>
            <button className="btn btn-accent" onClick={() => onNavigate('recruiter')}>
              <Briefcase size={16} /> Open Recruiter & Team Hiring
            </button>
          </div>
        </div>
      </div>

      <div className="grid-4">
        <div className="card">
          <div style={{ color: 'var(--text-muted)', fontSize: 12.5, marginBottom: 6 }}>Global Verified Builders</div>
          <div style={{ fontSize: 28, fontWeight: 800 }}>{m.builders ?? '—'}</div>
          <div style={{ fontSize: 12, color: 'var(--accent)', marginTop: 4 }}>Cross-timezone & multidisciplinary</div>
        </div>
        <div className="card">
          <div style={{ color: 'var(--text-muted)', fontSize: 12.5, marginBottom: 6 }}>Active Project Teams</div>
          <div style={{ fontSize: 28, fontWeight: 800 }}>{m.active_teams ?? '—'}</div>
          <div style={{ fontSize: 12, color: '#818cf8', marginTop: 4 }}>
            {m.whole_team_offers ?? 0} whole-team offers active
          </div>
        </div>
        <div className="card">
          <div style={{ color: 'var(--text-muted)', fontSize: 12.5, marginBottom: 6 }}>Verified Evidence Artifacts</div>
          <div style={{ fontSize: 28, fontWeight: 800 }}>{m.verified_evidence ?? '—'}</div>
          <div style={{ fontSize: 12, color: 'var(--warn)', marginTop: 4 }}>
            {m.open_human_reviews ?? 0} open human-review dispute(s)
          </div>
        </div>
        <div className="card">
          <div style={{ color: 'var(--text-muted)', fontSize: 12.5, marginBottom: 6 }}>Challenges & Open Roles</div>
          <div style={{ fontSize: 28, fontWeight: 800 }}>
            {(m.hackathons_and_challenges ?? 0) + (m.open_opportunities ?? 0) || '—'}
          </div>
          <div style={{ fontSize: 12, color: 'var(--cyan)', marginTop: 4 }}>
            {m.hackathons_and_challenges ?? 0} challenges · {m.open_opportunities ?? 0} roles
          </div>
        </div>
      </div>

      <div className="grid-3">
        <div className="card" style={{ cursor: 'pointer' }} onClick={() => onNavigate('formation')}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
            <Users color="#818cf8" size={20} />
            <h3>1. Complementarity Engine</h3>
          </div>
          <p style={{ color: 'var(--text-muted)', fontSize: 13.5, lineHeight: 1.55, margin: 0 }}>
            Multi-objective optimizer balances skill track coverage, leadership dynamics, UTC working-hour overlap,
            and prior collaboration graphs.
          </p>
        </div>

        <div className="card" style={{ cursor: 'pointer' }} onClick={() => onNavigate('verification')}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
            <ShieldCheck color="#10b981" size={20} />
            <h3>2. Fraud-Resistant Verification</h3>
          </div>
          <p style={{ color: 'var(--text-muted)', fontSize: 13.5, lineHeight: 1.55, margin: 0 }}>
            Distinguishes self-claims from verified evidence, protects non-coding parity, catches commit-count spam,
            and supports human dispute resolution.
          </p>
        </div>

        <div className="card" style={{ cursor: 'pointer' }} onClick={() => onNavigate('jobs')}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
            <Trophy color="#f59e0b" size={20} />
            <h3>3. Explainable Hiring & Team Pods</h3>
          </div>
          <p style={{ color: 'var(--text-muted)', fontSize: 13.5, lineHeight: 1.55, margin: 0 }}>
            Matches individuals with gap-closing hackathon paths, and lets employers hire established teams subject
            to every member&apos;s consent.
          </p>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
            <Scale size={18} color="#818cf8" />
            <h3>Responsible &amp; Transparent Intelligence</h3>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {(gov?.responsible_ai_principles || []).map((p: any) => (
              <div key={p.principle} className="card-subtle">
                <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 3 }}>{p.principle}</div>
                <div style={{ color: 'var(--text-muted)', fontSize: 12.5, lineHeight: 1.5 }}>{p.detail}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="card">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
            <Activity size={18} color="#10b981" />
            <h3>Live Governance &amp; Verification Audit Trail</h3>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 9, maxHeight: 430, overflowY: 'auto' }}>
            {(gov?.audit_logs || []).map((log: any) => (
              <div key={log.id} className="card-subtle" style={{ padding: '10px 12px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginBottom: 4 }}>
                  <span className="badge badge-primary">{log.event_type}</span>
                  <span className="mono" style={{ fontSize: 11, color: 'var(--text-dim)' }}>
                    {log.created_at?.slice(0, 19).replace('T', ' ')}
                  </span>
                </div>
                <div style={{ fontSize: 13, lineHeight: 1.45 }}>{log.summary}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
