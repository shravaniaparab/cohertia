import React, { useEffect, useState } from 'react';
import { Briefcase, CheckCircle2, AlertCircle, Sparkles, Send } from 'lucide-react';
import { api } from '../api';
import { JobMatch } from '../types';

interface JobsPageProps {
  activeUserId: string;
  onGoHackathons: () => void;
}

export const JobsPage: React.FC<JobsPageProps> = ({ activeUserId, onGoHackathons }) => {
  const [matches, setMatches] = useState<JobMatch[]>([]);
  const [appliedIds, setAppliedIds] = useState<Record<string, boolean>>({});
  const [typeFilter, setTypeFilter] = useState('');

  useEffect(() => {
    api.getJobMatches(activeUserId).then(setMatches).catch(console.error);
  }, [activeUserId]);

  const handleApply = async (m: JobMatch) => {
    await api.applyToOpportunity({
      opportunity_id: m.opportunity.id,
      applicant_type: 'individual',
      user_id: activeUserId,
      cover_note: 'Applying with Cohertia verified skill portfolio and project evidence.',
    });
    setAppliedIds((prev) => ({ ...prev, [m.opportunity.id]: true }));
  };

  const filtered = typeFilter
    ? matches.filter((m) => m.opportunity.opportunity_type === typeFilter || (typeFilter === 'remote' && m.opportunity.remote_policy === 'remote'))
    : matches;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, alignItems: 'center' }}>
        <div>
          <h2 style={{ fontSize: 22 }}>Personalised Job, Internship &amp; Opportunity Matching</h2>
          <p style={{ color: 'var(--text-muted)', fontSize: 13.5, margin: '4px 0 0' }}>
            Transparent fit explanations grounded in verified skills, salary/remote alignment, and actionable gap-closing hackathons.
          </p>
        </div>
        <select style={{ width: 'auto' }} value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="">All Opportunity Types</option>
          <option value="full_time">Full-Time</option>
          <option value="internship">Internship</option>
          <option value="remote">Remote</option>
          <option value="research">Research</option>
          <option value="freelance">Freelance</option>
          <option value="startup">Startup</option>
        </select>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {filtered.map((m) => {
          const opp = m.opportunity;
          return (
            <div key={opp.id} className="card">
              <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, marginBottom: 12 }}>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 5 }}>
                    <span className="badge badge-primary">{opp.opportunity_type.replace('_', ' ')}</span>
                    <span className="badge">{opp.location}</span>
                    {opp.international_eligible && <span className="badge badge-cyan">International Eligible</span>}
                    <span className="badge badge-verified">
                      ${Math.round(opp.salary_min / 1000)}k–${Math.round(opp.salary_max / 1000)}k {opp.currency}
                    </span>
                  </div>
                  <h3 style={{ fontSize: 18 }}>{opp.title}</h3>
                  <div style={{ fontSize: 13, color: '#c7d2fe', fontWeight: 600 }}>{opp.org_name} · {opp.domain}</div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ fontSize: 24, fontWeight: 800, color: '#6ee7b7' }}>{m.match_score}%</div>
                    <div style={{ fontSize: 11.5, color: 'var(--text-muted)' }}>Overall Fit</div>
                  </div>
                  <button
                    className={`btn ${appliedIds[opp.id] ? 'btn-accent' : 'btn-primary'}`}
                    disabled={appliedIds[opp.id]}
                    onClick={() => handleApply(m)}
                  >
                    {appliedIds[opp.id] ? 'Applied with Evidence' : <><Send size={14} /> Apply</>}
                  </button>
                </div>
              </div>

              <p style={{ fontSize: 13.5, color: 'var(--text-muted)', margin: '0 0 12px' }}>{opp.description}</p>

              <div className="grid-2">
                <div className="card-subtle">
                  <div style={{ fontWeight: 600, fontSize: 12.5, marginBottom: 6, color: '#6ee7b7' }}>
                    Why This Matches You (Skill Fit {m.breakdown.verified_skill_fit}% · Prefs {m.breakdown.preference_fit}%)
                  </div>
                  {m.why_it_matches.map((r, idx) => (
                    <div key={idx} style={{ display: 'flex', gap: 6, fontSize: 12.5, marginBottom: 4 }}>
                      <CheckCircle2 size={14} color="#10b981" style={{ flexShrink: 0, marginTop: 2 }} />
                      <span>{r}</span>
                    </div>
                  ))}
                  <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', marginTop: 8 }}>
                    {m.matched_skills.map((ms) => (
                      <span key={ms.skill} className={`badge ${ms.status === 'verified' ? 'badge-verified' : 'badge-warn'}`}>
                        {ms.skill} {ms.status === 'verified' ? `(${ms.verified_level}★ verified)` : '(self-reported)'}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="card-subtle">
                  <div style={{ fontWeight: 600, fontSize: 12.5, marginBottom: 6, color: '#fcd34d' }}>
                    Missing Qualifications &amp; Gap-Closing Paths
                  </div>
                  {m.missing_qualifications.length === 0 ? (
                    <div style={{ fontSize: 12.5, color: '#6ee7b7' }}>No missing required qualifications!</div>
                  ) : (
                    m.missing_qualifications.map((g, idx) => (
                      <div key={idx} style={{ display: 'flex', gap: 6, fontSize: 12.5, marginBottom: 4 }}>
                        <AlertCircle size={14} color="#f59e0b" style={{ flexShrink: 0, marginTop: 2 }} />
                        <span>{g}</span>
                      </div>
                    ))
                  )}
                  {m.upskilling_suggestions.length > 0 && (
                    <div style={{ marginTop: 8, paddingTop: 8, borderTop: '1px solid var(--border)' }}>
                      <div style={{ fontSize: 11.5, color: '#c7d2fe', marginBottom: 4 }}>
                        <Sparkles size={12} style={{ verticalAlign: -2 }} /> Recommended Hackathon to Prove Missing Skills:
                      </div>
                      {m.upskilling_suggestions.map((u) => (
                        <button key={u.hackathon_id} className="btn btn-sm" style={{ marginRight: 6 }} onClick={onGoHackathons}>
                          {u.title} ({u.bridges_skills.join(', ')})
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
