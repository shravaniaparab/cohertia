import React, { useEffect, useState } from 'react';
import { Building2, EyeOff, Users, Send, Plus, Trophy, ShieldCheck } from 'lucide-react';
import { api } from '../api';
import { UserProfile } from '../types';

interface RecruiterPageProps {
  onOpenPortfolio: (type: 'user' | 'team', id: string) => void;
}

export const RecruiterPage: React.FC<RecruiterPageProps> = ({ onOpenPortfolio }) => {
  const [mode, setMode] = useState<'teams' | 'individuals' | 'post'>('teams');
  const [blindMode, setBlindMode] = useState(false);
  const [skillQuery, setSkillQuery] = useState('Python, PyTorch, React');
  const [discoveredTeams, setDiscoveredTeams] = useState<any[]>([]);
  const [candidates, setCandidates] = useState<UserProfile[]>([]);
  const [offers, setOffers] = useState<any[]>([]);

  const [offerModalTeam, setOfferModalTeam] = useState<any>(null);
  const [offerForm, setOfferForm] = useState({
    org_name: 'NovaScale Labs',
    title: 'Founding Applied AI Product Pod',
    engagement_type: 'startup_hiring',
    compensation: '$420,000 Team Package + Equity',
    message: 'Impressed by your verified collaboration and reproducible delivery scores. Would love to engage your full team.',
  });

  const [oppForm, setOppForm] = useState({
    org_name: 'NovaScale Labs',
    title: '',
    opportunity_type: 'full_time',
    target_mode: 'both',
    location: 'Global Remote',
    remote_policy: 'remote',
    salary_min: 110000,
    salary_max: 155000,
    required_skills: 'Python, React, FastAPI',
    domain: 'AI Infrastructure',
    description: '',
  });
  const [hackForm, setHackForm] = useState({
    title: '',
    organizer: 'NovaScale Labs',
    sponsor: 'NovaScale Labs',
    domain: 'AI Infrastructure',
    description: '',
    problem_statement: '',
    desired_skills: 'Python, PyTorch, TypeScript',
    prize_pool: '$20,000 + Team Pilot Offer',
  });
  const [toast, setToast] = useState('');

  const refresh = async () => {
    const [t, u, o] = await Promise.all([
      api.discoverTeams({ required_skills: skillQuery, blind_mode: blindMode }),
      api.listUsers('recruiter', blindMode),
      api.listTeamOffers(),
    ]);
    setDiscoveredTeams(t);
    setCandidates(u);
    setOffers(o);
  };

  useEffect(() => {
    refresh().catch(console.error);
  }, [blindMode]);

  const handleSendTeamOffer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!offerModalTeam) return;
    await api.createTeamOffer({
      ...offerForm,
      team_id: offerModalTeam.team_id,
    });
    setToast(`Whole-team offer sent to ${offerModalTeam.name}! Waiting for individual member consent.`);
    setOfferModalTeam(null);
    await refresh();
  };

  const handlePostOpp = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.createOpportunity({
      ...oppForm,
      required_skills: oppForm.required_skills.split(',').map((s) => s.trim()).filter(Boolean),
    });
    setOppForm({ ...oppForm, title: '', description: '' });
    setToast('Opportunity published to Cohertia matching engine!');
  };

  const handleSponsorHack = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.createHackathon({
      ...hackForm,
      kind: 'industry_challenge',
      desired_skills: hackForm.desired_skills.split(',').map((s) => s.trim()).filter(Boolean),
    });
    setHackForm({ ...hackForm, title: '', description: '', problem_statement: '' });
    setToast('Sponsored industry challenge published!');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, alignItems: 'center' }}>
        <div>
          <h2 style={{ fontSize: 22 }}>Recruiter &amp; Organisation Dashboard</h2>
          <p style={{ color: 'var(--text-muted)', fontSize: 13.5, margin: '4px 0 0' }}>
            Discover verified individuals &amp; established cross-functional teams, sponsor challenges, and send consent-gated team offers.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
          <button
            className={`btn ${blindMode ? 'btn-accent' : ''}`}
            onClick={() => setBlindMode(!blindMode)}
            title="Hides candidate names, locations, and personal links during initial merit screening"
          >
            <EyeOff size={15} /> Blind-Credential Mode: {blindMode ? 'ON' : 'OFF'}
          </button>
          <div className="pill-tabs">
            <button className={`pill-tab ${mode === 'teams' ? 'active' : ''}`} onClick={() => setMode('teams')}>Whole-Team Discovery</button>
            <button className={`pill-tab ${mode === 'individuals' ? 'active' : ''}`} onClick={() => setMode('individuals')}>Verified Talent</button>
            <button className={`pill-tab ${mode === 'post' ? 'active' : ''}`} onClick={() => setMode('post')}>Post Role / Sponsor</button>
          </div>
        </div>
      </div>

      {toast && <div className="badge badge-verified" style={{ alignSelf: 'flex-start', padding: '7px 12px' }}>{toast}</div>}

      {mode === 'teams' && (
        <>
          <div className="card" style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
            <input
              placeholder="Filter teams by required skills (e.g. Python, PyTorch, React, Rust)"
              value={skillQuery}
              onChange={(e) => setSkillQuery(e.target.value)}
            />
            <button className="btn btn-primary" onClick={refresh}>Search Teams</button>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            {discoveredTeams.map((t) => (
              <div key={t.team_id} className="card">
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, marginBottom: 10 }}>
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 4 }}>
                      <h3 style={{ fontSize: 19 }}>{t.name}</h3>
                      <span className="badge badge-verified">{t.match_score}% Match</span>
                      <span className="badge badge-primary">Skill Coverage {t.collective_skill_coverage_pct}%</span>
                      <span className="badge badge-cyan">Repro {Math.round(t.avg_reproducibility_score * 100)}%</span>
                      <span className="badge">Consent Ready: {t.consent_ready_members}</span>
                    </div>
                    <div style={{ fontSize: 13.5, fontWeight: 600 }}>{t.project_title}</div>
                    <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginTop: 2 }}>{t.project_summary}</div>
                  </div>
                  <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
                    {!blindMode && (
                      <button className="btn btn-sm" onClick={() => onOpenPortfolio('team', t.team_id)}>
                        Inspect Team Portfolio
                      </button>
                    )}
                    <button className="btn btn-primary btn-sm" onClick={() => setOfferModalTeam(t)}>
                      <Send size={13} /> Propose Whole-Team Offer
                    </button>
                  </div>
                </div>

                <div className="grid-4">
                  {t.members.map((m: any) => (
                    <div key={m.user_id} className="card-subtle">
                      <div style={{ fontWeight: 600, fontSize: 13 }}>{m.name}</div>
                      <div style={{ fontSize: 11.5, color: '#c7d2fe' }}>{m.role_in_team}</div>
                      <div style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 3 }}>
                        Collab {Math.round(m.collaboration_score * 100)}%
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>

          {offerModalTeam && (
            <form className="card" onSubmit={handleSendTeamOffer} style={{ borderColor: 'var(--primary)', display: 'flex', flexDirection: 'column', gap: 10 }}>
              <h3>Propose Whole-Team Opportunity to {offerModalTeam.name}</h3>
              <div style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
                This offer is gated by individual consent: every team member must approve before advancing.
              </div>
              <div className="grid-3">
                <input required placeholder="Organization name" value={offerForm.org_name} onChange={(e) => setOfferForm({ ...offerForm, org_name: e.target.value })} />
                <input required placeholder="Engagement title" value={offerForm.title} onChange={(e) => setOfferForm({ ...offerForm, title: e.target.value })} />
                <select value={offerForm.engagement_type} onChange={(e) => setOfferForm({ ...offerForm, engagement_type: e.target.value })}>
                  <option value="startup_hiring">Startup Hiring</option>
                  <option value="project_contract">Project-Based Contract</option>
                  <option value="group_internship">Group Internship</option>
                  <option value="research_collaboration">Research Collaboration</option>
                  <option value="product_development">Cross-Functional Product Dev</option>
                </select>
              </div>
              <input required placeholder="Compensation / Budget" value={offerForm.compensation} onChange={(e) => setOfferForm({ ...offerForm, compensation: e.target.value })} />
              <textarea required rows={2} value={offerForm.message} onChange={(e) => setOfferForm({ ...offerForm, message: e.target.value })} />
              <div style={{ display: 'flex', gap: 8 }}>
                <button className="btn btn-primary" type="submit">Send Consent-Gated Offer</button>
                <button className="btn" type="button" onClick={() => setOfferModalTeam(null)}>Cancel</button>
              </div>
            </form>
          )}

          <div className="card">
            <h3 style={{ marginBottom: 10 }}>Active Whole-Team Recruitment Offers</h3>
            {offers.map((o) => (
              <div key={o.id} className="card-subtle" style={{ marginBottom: 8 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                  <div><strong>{o.org_name}</strong> → <strong>{o.team_name}</strong> · {o.title}</div>
                  <span className={`badge ${o.status === 'all_members_consented' ? 'badge-verified' : 'badge-warn'}`}>{o.status}</span>
                </div>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 6 }}>
                  {Object.entries(o.member_consents || {}).map(([uid, info]: [string, any]) => (
                    <span key={uid} className={`badge ${info.decision === 'approved' ? 'badge-verified' : 'badge-warn'}`}>
                      {blindMode ? `Member-${uid.slice(-3)}` : info.name}: {info.decision}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      {mode === 'individuals' && (
        <div className="grid-2">
          {candidates.map((c) => {
            const verifiedSkills = c.skills.filter((s) => s.verified_level > 0 && s.confidence >= 0.45);
            return (
              <div key={c.id} className="card">
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                  <div>
                    <h3 style={{ fontSize: 17 }}>{c.name}</h3>
                    <div style={{ fontSize: 12.5, color: '#c7d2fe' }}>{c.headline}</div>
                  </div>
                  <span className="badge badge-verified">
                    <ShieldCheck size={12} /> Collab {Math.round(c.collaboration_score * 100)}%
                  </span>
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 10 }}>
                  {c.location} · {c.experience_years} yrs · {c.availability_hours}h/wk
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5, marginBottom: 10 }}>
                  {verifiedSkills.map((s) => (
                    <span key={s.name} className="badge badge-verified">
                      {s.name} {s.verified_level}/5 ({Math.round(s.confidence * 100)}%)
                    </span>
                  ))}
                </div>
                {!blindMode && (
                  <button className="btn btn-sm" onClick={() => onOpenPortfolio('user', c.id)}>
                    Inspect Verified Evidence Portfolio
                  </button>
                )}
              </div>
            );
          })}
        </div>
      )}

      {mode === 'post' && (
        <div className="grid-2">
          <form className="card" onSubmit={handlePostOpp} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}><Building2 size={18} color="#818cf8" /><h3>Publish Job / Team Contract</h3></div>
            <input required placeholder="Organization" value={oppForm.org_name} onChange={(e) => setOppForm({ ...oppForm, org_name: e.target.value })} />
            <input required placeholder="Role or Contract Title" value={oppForm.title} onChange={(e) => setOppForm({ ...oppForm, title: e.target.value })} />
            <div className="grid-2">
              <select value={oppForm.opportunity_type} onChange={(e) => setOppForm({ ...oppForm, opportunity_type: e.target.value })}>
                <option value="full_time">Full-Time</option>
                <option value="internship">Internship</option>
                <option value="team_contract">Whole-Team Contract</option>
                <option value="startup">Startup Role</option>
                <option value="research">Research</option>
              </select>
              <select value={oppForm.target_mode} onChange={(e) => setOppForm({ ...oppForm, target_mode: e.target.value })}>
                <option value="individual">Individual</option>
                <option value="team">Whole Team</option>
                <option value="both">Individual or Team</option>
              </select>
            </div>
            <input required placeholder="Required skills (comma-separated)" value={oppForm.required_skills} onChange={(e) => setOppForm({ ...oppForm, required_skills: e.target.value })} />
            <textarea required rows={3} placeholder="Role description & technical requirements" value={oppForm.description} onChange={(e) => setOppForm({ ...oppForm, description: e.target.value })} />
            <button className="btn btn-primary" type="submit"><Plus size={14} /> Publish Opportunity</button>
          </form>

          <form className="card" onSubmit={handleSponsorHack} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}><Trophy size={18} color="#f59e0b" /><h3>Sponsor Industry Challenge</h3></div>
            <input required placeholder="Challenge title" value={hackForm.title} onChange={(e) => setHackForm({ ...hackForm, title: e.target.value })} />
            <input required placeholder="Sponsor organization" value={hackForm.sponsor} onChange={(e) => setHackForm({ ...hackForm, sponsor: e.target.value })} />
            <input required placeholder="Desired skills (comma-separated)" value={hackForm.desired_skills} onChange={(e) => setHackForm({ ...hackForm, desired_skills: e.target.value })} />
            <input required placeholder="Prize pool / Hiring fast-track" value={hackForm.prize_pool} onChange={(e) => setHackForm({ ...hackForm, prize_pool: e.target.value })} />
            <textarea required rows={3} placeholder="Problem statement & evaluation rubric" value={hackForm.problem_statement} onChange={(e) => setHackForm({ ...hackForm, problem_statement: e.target.value })} />
            <button className="btn btn-accent" type="submit"><Plus size={14} /> Launch Sponsored Challenge</button>
          </form>
        </div>
      )}
    </div>
  );
};
