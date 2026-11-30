import React, { useEffect, useState } from 'react';
import { Github, ShieldCheck, Eye, Globe, Clock, Plus, RefreshCw, Share2, Lock } from 'lucide-react';
import { api } from '../api';
import { UserProfile } from '../types';
import { GrowthTimelineChart } from '../components/SkillRadar';

interface ProfilePageProps {
  activeUserId: string;
  onUserUpdated: () => void;
  onOpenPortfolio: (type: 'user' | 'team', id: string) => void;
}

export const ProfilePage: React.FC<ProfilePageProps> = ({ activeUserId, onUserUpdated, onOpenPortfolio }) => {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [githubInput, setGithubInput] = useState('');
  const [syncing, setSyncing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [newSkill, setNewSkill] = useState({ name: '', track: 'backend', category: 'technical', self_rating: 4 });
  const [statusMsg, setStatusMsg] = useState('');

  const load = async () => {
    const data = await api.getUser(activeUserId, 'owner');
    setProfile(data);
    setGithubInput(data.integrations?.github_username || '');
  };

  useEffect(() => {
    load().catch(console.error);
  }, [activeUserId]);

  const handleSyncGithub = async () => {
    setSyncing(true);
    setStatusMsg('');
    try {
      const res = await api.syncGithub(activeUserId, githubInput);
      setStatusMsg(`Synced GitHub (${res.integrations?.github_stats?.source || 'ok'})`);
      await load();
    } finally {
      setSyncing(false);
    }
  };

  const handleAddSkill = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile || !newSkill.name.trim()) return;
    setSaving(true);
    try {
      const updatedSkills = [
        ...profile.skills,
        {
          name: newSkill.name.trim(),
          track: newSkill.track,
          category: newSkill.category,
          self_rating: Number(newSkill.self_rating),
          verified_level: 0,
          confidence: 0,
          years_experience: 1,
          evidence_count: 0,
          evidence_ids: [],
        },
      ];
      await api.updateUser(activeUserId, { skills: updatedSkills });
      setNewSkill({ name: '', track: 'backend', category: 'technical', self_rating: 4 });
      setStatusMsg('Skill added to profile (marked as Self-Reported until verified by evidence).');
      await load();
      onUserUpdated();
    } finally {
      setSaving(false);
    }
  };

  const toggleVisibility = async (key: keyof UserProfile['visibility_settings']) => {
    if (!profile) return;
    const next = { ...profile.visibility_settings, [key]: !profile.visibility_settings[key] };
    await api.updateUser(activeUserId, { visibility_settings: next });
    await load();
    setStatusMsg('Privacy & visibility settings updated.');
  };

  const changeProfileVisibility = async (val: string) => {
    if (!profile) return;
    const next = { ...profile.visibility_settings, profile_visibility: val };
    await api.updateUser(activeUserId, { visibility_settings: next });
    await load();
    setStatusMsg(`Profile visibility set to ${val}.`);
  };

  if (!profile) return <div className="card">Loading dynamic profile...</div>;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 6 }}>
            <h2 style={{ fontSize: 24 }}>{profile.name}</h2>
            <span className="badge badge-verified">
              Collab {Math.round(profile.collaboration_score * 100)}%
            </span>
            <span className="badge badge-primary">
              Reliability {Math.round(profile.reliability_score * 100)}%
            </span>
          </div>
          <div style={{ color: '#c7d2fe', fontWeight: 500, marginBottom: 6 }}>{profile.headline}</div>
          <p style={{ color: 'var(--text-muted)', fontSize: 13.5, margin: 0, maxWidth: 720 }}>{profile.bio}</p>
          <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap', marginTop: 12, fontSize: 12.5, color: 'var(--text-muted)' }}>
            <span><Globe size={13} style={{ verticalAlign: -2 }} /> {profile.location} (UTC{profile.timezone_offset >= 0 ? `+${profile.timezone_offset}` : profile.timezone_offset})</span>
            <span><Clock size={13} style={{ verticalAlign: -2 }} /> {profile.availability_hours}h/wk · {profile.active_window} local</span>
            <span>Lead Pref: <strong>{profile.leadership_preference}</strong></span>
            <span>Comm: <strong>{profile.communication_style}</strong></span>
          </div>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, alignItems: 'flex-end' }}>
          <button className="btn btn-primary" onClick={() => onOpenPortfolio('user', profile.id)}>
            <Share2 size={15} /> Open Shareable Evidence Portfolio
          </button>
          {statusMsg && <span className="badge badge-cyan">{statusMsg}</span>}
        </div>
      </div>

      <div className="grid-2">
        {/* Skills: Self-Reported vs Verified Demonstrated */}
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <div>
              <h3>Verified vs. Self-Reported Skills</h3>
              <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                Automatically evolves from GitHub artifacts, assessments, and non-coding deliverables
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 16 }}>
            {profile.skills.map((s) => {
              const isVerified = s.verified_level > 0 && s.confidence >= 0.45;
              return (
                <div key={s.name} className="card-subtle">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                      <strong>{s.name}</strong>
                      <span className="badge">{s.track}</span>
                      <span className="badge">{s.category === 'non_technical' ? 'Non-Coding' : 'Technical'}</span>
                    </div>
                    {isVerified ? (
                      <span className="badge badge-verified">
                        <ShieldCheck size={12} /> Verified {s.verified_level}/5 · {Math.round(s.confidence * 100)}% conf ({s.evidence_count} ev)
                      </span>
                    ) : (
                      <span className="badge badge-warn">Self-Reported {s.self_rating}/5 (0 verified)</span>
                    )}
                  </div>
                  <div className="progress-track">
                    <div
                      className="progress-fill"
                      style={{
                        width: `${((isVerified ? s.verified_level : s.self_rating * 0.7) / 5) * 100}%`,
                        opacity: isVerified ? 1 : 0.45,
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          <form onSubmit={handleAddSkill} style={{ display: 'grid', gridTemplateColumns: '1.4fr 1fr 1fr auto', gap: 8 }}>
            <input
              placeholder="Add skill (e.g., GraphQL, Pitching)"
              value={newSkill.name}
              onChange={(e) => setNewSkill({ ...newSkill, name: e.target.value })}
            />
            <select value={newSkill.track} onChange={(e) => setNewSkill({ ...newSkill, track: e.target.value })}>
              <option value="backend">backend</option>
              <option value="frontend">frontend</option>
              <option value="ai_ml">ai_ml</option>
              <option value="product_design">product_design</option>
              <option value="devops_security">devops_security</option>
              <option value="leadership_ops">leadership_ops</option>
            </select>
            <select value={newSkill.category} onChange={(e) => setNewSkill({ ...newSkill, category: e.target.value })}>
              <option value="technical">technical</option>
              <option value="non_technical">non_technical</option>
              <option value="domain">domain</option>
            </select>
            <button className="btn btn-primary" disabled={saving} type="submit">
              <Plus size={14} /> Add
            </button>
          </form>
        </div>

        {/* Dynamic Evolution + Integrations + Privacy */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          <div className="card">
            <h3 style={{ marginBottom: 4 }}>Skill &amp; Collaboration Growth History</h3>
            <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 10 }}>
              Purple: Avg Verified Skill (0–5) · Green Dashed: Collaboration Trajectory
            </div>
            <GrowthTimelineChart history={profile.skill_history} />
          </div>

          <div className="card">
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10 }}>
              <Github size={17} /> <h3>GitHub, LinkedIn &amp; Portfolio Integration</h3>
            </div>
            <div style={{ display: 'flex', gap: 8, marginBottom: 10 }}>
              <input
                value={githubInput}
                onChange={(e) => setGithubInput(e.target.value)}
                placeholder="GitHub username"
              />
              <button className="btn btn-primary" onClick={handleSyncGithub} disabled={syncing}>
                <RefreshCw size={14} /> {syncing ? 'Syncing...' : 'Sync GitHub'}
              </button>
            </div>
            {profile.integrations?.github_stats?.top_repos && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                  Source: <span className="mono">{profile.integrations.github_stats.source}</span> · Languages:{' '}
                  {(profile.integrations.github_stats.languages || []).join(', ')}
                </div>
                {profile.integrations.github_stats.top_repos.slice(0, 2).map((repo: any) => (
                  <div key={repo.name} className="card-subtle" style={{ padding: '8px 10px', fontSize: 12.5 }}>
                    <strong>{repo.name}</strong> ({repo.language || 'Multi'}) — {repo.description}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10 }}>
              <Lock size={16} color="#818cf8" /> <h3>Privacy, Visibility &amp; Consent Controls</h3>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, alignItems: 'center' }}>
              <div>
                <label className="field-label">Portfolio Visibility</label>
                <select
                  value={profile.visibility_settings.profile_visibility}
                  onChange={(e) => changeProfileVisibility(e.target.value)}
                >
                  <option value="public">Public Portfolio</option>
                  <option value="recruiters_only">Verified Recruiters Only</option>
                  <option value="team_only">Teammates Only</option>
                  <option value="private">Private</option>
                </select>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: 12.5 }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    style={{ width: 'auto' }}
                    checked={profile.visibility_settings.show_salary_expectations}
                    onChange={() => toggleVisibility('show_salary_expectations')}
                  />
                  Show salary expectations
                </label>
                <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    style={{ width: 'auto' }}
                    checked={profile.visibility_settings.show_peer_reviews}
                    onChange={() => toggleVisibility('show_peer_reviews')}
                  />
                  Show peer evaluations
                </label>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Evidence Ledger */}
      <div className="card">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <Eye size={17} color="#10b981" /> <h3>Supporting Evidence &amp; Achievements</h3>
        </div>
        <div className="grid-2">
          {(profile.evidence || []).map((ev) => (
            <div key={ev.id} className="card-subtle">
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                <span className="badge badge-primary">{ev.skill_name}</span>
                <span className={`badge ${ev.status === 'verified' ? 'badge-verified' : 'badge-warn'}`}>
                  {ev.status} · {ev.quality_score}/5 ({Math.round(ev.confidence * 100)}% conf)
                </span>
              </div>
              <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 4 }}>{ev.title}</div>
              <div style={{ color: 'var(--text-muted)', fontSize: 12.5 }}>{ev.description}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
