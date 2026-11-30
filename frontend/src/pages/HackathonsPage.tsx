import React, { useEffect, useState } from 'react';
import { Trophy, Sparkles, Plus, ExternalLink } from 'lucide-react';
import { api } from '../api';
import { Hackathon, Team } from '../types';

interface HackathonsPageProps {
  onFormTeamForHackathon: (hackathonId: string) => void;
}

export const HackathonsPage: React.FC<HackathonsPageProps> = ({ onFormTeamForHackathon }) => {
  const [hackathons, setHackathons] = useState<Hackathon[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [selectedTeam, setSelectedTeam] = useState('');
  const [recs, setRecs] = useState<any[]>([]);
  const [kindFilter, setKindFilter] = useState('');
  const [showCustomForm, setShowCustomForm] = useState(false);
  const [idea, setIdea] = useState({
    title: '',
    organizer: 'Community Builder',
    domain: 'AI Infrastructure',
    description: '',
    problem_statement: '',
    desired_skills: 'Python, React, UX Research',
    kind: 'platform_problem',
  });

  const load = async () => {
    const [h, t] = await Promise.all([api.listHackathons(kindFilter || undefined), api.listTeams()]);
    setHackathons(h);
    setTeams(t);
    if (!selectedTeam && t.length > 0) setSelectedTeam(t[0].id);
  };

  useEffect(() => {
    load().catch(console.error);
  }, [kindFilter]);

  useEffect(() => {
    if (selectedTeam) {
      api.recommendHackathonsForTeam(selectedTeam).then(setRecs).catch(console.error);
    }
  }, [selectedTeam]);

  const handleSubmitIdea = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.createHackathon({
      ...idea,
      desired_skills: idea.desired_skills.split(',').map((s) => s.trim()).filter(Boolean),
    });
    setIdea({ ...idea, title: '', description: '', problem_statement: '' });
    setShowCustomForm(false);
    await load();
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, alignItems: 'center' }}>
        <div>
          <h2 style={{ fontSize: 22 }}>Hackathon &amp; Innovation Ecosystem</h2>
          <p style={{ color: 'var(--text-muted)', fontSize: 13.5, margin: '4px 0 0' }}>
            Platform problem statements, industry-sponsored challenges, external hackathons, and custom project proposals.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          <select style={{ width: 'auto' }} value={kindFilter} onChange={(e) => setKindFilter(e.target.value)}>
            <option value="">All Challenge Tracks</option>
            <option value="platform_problem">Platform Problems</option>
            <option value="industry_challenge">Industry-Sponsored</option>
            <option value="research_track">Research &amp; Innovation</option>
            <option value="external_hackathon">External Hackathons</option>
          </select>
          <button className="btn btn-primary" onClick={() => setShowCustomForm(!showCustomForm)}>
            <Plus size={15} /> Submit Project Idea / Track
          </button>
        </div>
      </div>

      {showCustomForm && (
        <form className="card" onSubmit={handleSubmitIdea} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <h3>Propose Custom Project Idea or External Hackathon Track</h3>
          <div className="grid-3">
            <input required placeholder="Project / Challenge title" value={idea.title} onChange={(e) => setIdea({ ...idea, title: e.target.value })} />
            <input required placeholder="Domain (e.g., FinTech, Climate Tech)" value={idea.domain} onChange={(e) => setIdea({ ...idea, domain: e.target.value })} />
            <select value={idea.kind} onChange={(e) => setIdea({ ...idea, kind: e.target.value })}>
              <option value="platform_problem">Custom Project Idea</option>
              <option value="external_hackathon">External Hackathon</option>
              <option value="research_track">Research &amp; Innovation</option>
            </select>
          </div>
          <input required placeholder="Desired skills (comma-separated)" value={idea.desired_skills} onChange={(e) => setIdea({ ...idea, desired_skills: e.target.value })} />
          <textarea required rows={2} placeholder="Short description" value={idea.description} onChange={(e) => setIdea({ ...idea, description: e.target.value })} />
          <textarea required rows={2} placeholder="Problem statement & success criteria" value={idea.problem_statement} onChange={(e) => setIdea({ ...idea, problem_statement: e.target.value })} />
          <button className="btn btn-primary" style={{ alignSelf: 'flex-start' }} type="submit">Publish to Ecosystem</button>
        </form>
      )}

      {/* AI Problem Recommendations for a Team */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10, marginBottom: 14, alignItems: 'center' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Sparkles size={18} color="#818cf8" />
            <h3>Personalised Problem Recommendations for Team</h3>
          </div>
          <select style={{ width: 'auto' }} value={selectedTeam} onChange={(e) => setSelectedTeam(e.target.value)}>
            {teams.map((t) => (
              <option key={t.id} value={t.id}>{t.name}</option>
            ))}
          </select>
        </div>
        <div className="grid-3">
          {recs.slice(0, 3).map((r) => (
            <div key={r.hackathon.id} className="card-subtle">
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                <span className="badge badge-primary">{r.hackathon.domain}</span>
                <span className="badge badge-verified">{r.fit_score}% Team Fit</span>
              </div>
              <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 5 }}>{r.hackathon.title}</div>
              <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginBottom: 8 }}>{r.reason}</div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
                {r.matched_skills.map((s: string) => (
                  <span key={s} className="badge badge-cyan">{s}</span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Full Catalog */}
      <div className="grid-2">
        {hackathons.map((h) => (
          <div key={h.id} className="card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 12 }}>
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  <span className="badge badge-primary">{h.kind.replace('_', ' ')}</span>
                  <span className="badge">{h.domain}</span>
                  {h.sponsor && <span className="badge badge-verified">Sponsor: {h.sponsor}</span>}
                </div>
                <span className="mono" style={{ fontSize: 12, color: 'var(--text-dim)' }}>Due {h.deadline}</span>
              </div>
              <h3 style={{ fontSize: 17, marginBottom: 6 }}>{h.title}</h3>
              <p style={{ fontSize: 13.5, color: 'var(--text-muted)', margin: '0 0 8px' }}>{h.description}</p>
              <div className="card-subtle" style={{ fontSize: 12.5, marginBottom: 10 }}>
                <strong>Problem:</strong> {h.problem_statement}
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5 }}>
                {h.desired_skills.map((s) => (
                  <span key={s} className="badge">{s}</span>
                ))}
              </div>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: 10, borderTop: '1px solid var(--border)' }}>
              <span style={{ fontSize: 12.5, color: '#fcd34d', fontWeight: 600 }}>
                <Trophy size={13} style={{ verticalAlign: -2 }} /> {h.prize_pool}
              </span>
              <div style={{ display: 'flex', gap: 8 }}>
                {h.is_external && h.external_url && (
                  <a className="btn btn-sm" href={h.external_url} target="_blank" rel="noreferrer">
                    External <ExternalLink size={12} />
                  </a>
                )}
                <button className="btn btn-primary btn-sm" onClick={() => onFormTeamForHackathon(h.id)}>
                  Form Team for This
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
