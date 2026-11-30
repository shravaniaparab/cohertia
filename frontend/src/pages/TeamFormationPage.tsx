import React, { useEffect, useState } from 'react';
import { Sparkles, Users, Clock, CheckCircle2, Rocket } from 'lucide-react';
import { api } from '../api';
import { Hackathon, TeamFormationRecommendation, UserProfile } from '../types';
import { TrackRadar } from '../components/SkillRadar';

interface TeamFormationPageProps {
  activeUserId: string;
  onTeamCreated: (teamId: string) => void;
}

export const TeamFormationPage: React.FC<TeamFormationPageProps> = ({ activeUserId, onTeamCreated }) => {
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [hackathons, setHackathons] = useState<Hackathon[]>([]);
  const [targetHackathon, setTargetHackathon] = useState('hck_grid');
  const [anchorUser, setAnchorUser] = useState(activeUserId);
  const [teamSize, setTeamSize] = useState(4);
  const [desiredSkills, setDesiredSkills] = useState('Python, PyTorch, React, UX Research');
  const [weights, setWeights] = useState({
    complementarity: 0.40,
    compatibility: 0.25,
    timezone: 0.20,
    proficiency: 0.15,
  });
  const [result, setResult] = useState<{ recommendations: TeamFormationRecommendation[]; evaluated_combinations: number; algorithm: string } | null>(null);
  const [loading, setLoading] = useState(false);
  const [creatingIdx, setCreatingIdx] = useState<number | null>(null);

  useEffect(() => {
    Promise.all([api.listUsers(), api.listHackathons()]).then(([u, h]) => {
      setUsers(u);
      setHackathons(h);
    });
  }, []);

  useEffect(() => {
    setAnchorUser(activeUserId);
  }, [activeUserId]);

  const runOptimizer = async () => {
    setLoading(true);
    try {
      const data = await api.formTeams({
        target_hackathon_id: targetHackathon || null,
        anchor_user_id: anchorUser || null,
        team_size: teamSize,
        num_recommendations: 3,
        desired_skills: desiredSkills.split(',').map((s) => s.trim()).filter(Boolean),
        weight_complementarity: weights.complementarity,
        weight_compatibility: weights.compatibility,
        weight_timezone_availability: weights.timezone,
        weight_verified_proficiency: weights.proficiency,
      });
      setResult(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runOptimizer();
  }, []);

  const launchWorkspace = async (rec: TeamFormationRecommendation, idx: number) => {
    setCreatingIdx(idx);
    try {
      const roles: Record<string, string> = {};
      rec.members.forEach((m) => {
        roles[m.user_id] = m.suggested_role;
      });
      const hObj = hackathons.find((h) => h.id === targetHackathon);
      const created = await api.createTeam({
        name: `Cohertia Pod #${idx + 1}`,
        tagline: `AI-formed ${rec.members.length}-person cross-functional squad (${rec.overall_score}% synergy)`,
        hackathon_id: targetHackathon || null,
        project_title: hObj ? `${hObj.title} — Solution Pod` : 'Cross-Functional Innovation Build',
        project_summary: rec.rationale.join(' '),
        project_type: hObj?.kind === 'industry_challenge' ? 'industry_challenge' : 'platform_hackathon',
        member_roles: roles,
        formation_rationale: { subscores: rec.subscores, overlap_window_utc: rec.overlap_window_utc },
      });
      onTeamCreated(created.id);
    } finally {
      setCreatingIdx(null);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12, marginBottom: 16 }}>
          <div>
            <h2 style={{ fontSize: 22 }}>AI-Powered Complementary Team Formation</h2>
            <p style={{ color: 'var(--text-muted)', fontSize: 13.5, margin: '4px 0 0' }}>
              Multi-objective optimizer maximizing skill complementarity, leadership balance, UTC overlap, and collaboration graph history.
            </p>
          </div>
          <button className="btn btn-primary" onClick={runOptimizer} disabled={loading}>
            <Sparkles size={15} /> {loading ? 'Optimizing...' : 'Run Team Formation Solver'}
          </button>
        </div>

        <div className="grid-4" style={{ marginBottom: 14 }}>
          <div>
            <label className="field-label">Target Challenge / Problem</label>
            <select value={targetHackathon} onChange={(e) => setTargetHackathon(e.target.value)}>
              <option value="">Custom Project (General Tracks)</option>
              {hackathons.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.title}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="field-label">Anchor Member (Optional)</label>
            <select value={anchorUser} onChange={(e) => setAnchorUser(e.target.value)}>
              <option value="">Any optimal combination</option>
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name} ({u.leadership_preference})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="field-label">Team Size</label>
            <select value={teamSize} onChange={(e) => setTeamSize(Number(e.target.value))}>
              <option value={3}>3 Builders</option>
              <option value={4}>4 Builders (Recommended)</option>
              <option value={5}>5 Builders</option>
            </select>
          </div>
          <div>
            <label className="field-label">Desired Skills (Comma-Separated)</label>
            <input value={desiredSkills} onChange={(e) => setDesiredSkills(e.target.value)} />
          </div>
        </div>

        <div className="grid-4" style={{ paddingTop: 10, borderTop: '1px solid var(--border)' }}>
          <div>
            <label className="field-label">Complementarity Weight: {Math.round(weights.complementarity * 100)}%</label>
            <input type="range" min="0.1" max="0.7" step="0.05" value={weights.complementarity} onChange={(e) => setWeights({ ...weights, complementarity: Number(e.target.value) })} />
          </div>
          <div>
            <label className="field-label">Compatibility Weight: {Math.round(weights.compatibility * 100)}%</label>
            <input type="range" min="0.05" max="0.6" step="0.05" value={weights.compatibility} onChange={(e) => setWeights({ ...weights, compatibility: Number(e.target.value) })} />
          </div>
          <div>
            <label className="field-label">Timezone Overlap Weight: {Math.round(weights.timezone * 100)}%</label>
            <input type="range" min="0.05" max="0.5" step="0.05" value={weights.timezone} onChange={(e) => setWeights({ ...weights, timezone: Number(e.target.value) })} />
          </div>
          <div>
            <label className="field-label">Verified Proficiency Weight: {Math.round(weights.proficiency * 100)}%</label>
            <input type="range" min="0.05" max="0.5" step="0.05" value={weights.proficiency} onChange={(e) => setWeights({ ...weights, proficiency: Number(e.target.value) })} />
          </div>
        </div>
      </div>

      {result && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
            Evaluated <strong>{result.evaluated_combinations}</strong> combinations via{' '}
            <span className="mono">{result.algorithm}</span>
          </div>

          {result.recommendations.map((rec, idx) => (
            <div key={idx} className="card" style={{ borderColor: idx === 0 ? 'var(--border-strong)' : 'var(--border)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12, marginBottom: 16 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                  <div
                    style={{
                      width: 54,
                      height: 54,
                      borderRadius: 12,
                      background: 'var(--primary-soft)',
                      border: '1px solid var(--border-strong)',
                      display: 'grid',
                      placeItems: 'center',
                      fontWeight: 800,
                      fontSize: 18,
                      color: '#c7d2fe',
                    }}
                  >
                    {rec.overall_score}%
                  </div>
                  <div>
                    <h3 style={{ fontSize: 18 }}>
                      Recommended Team #{idx + 1} {idx === 0 && <span className="badge badge-verified">Top Optimal Match</span>}
                    </h3>
                    <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginTop: 6, fontSize: 12 }}>
                      <span className="badge badge-primary">Complementarity {rec.subscores.complementarity}%</span>
                      <span className="badge badge-cyan">Compatibility {rec.subscores.compatibility}%</span>
                      <span className="badge badge-verified">TZ Overlap {rec.subscores.timezone_availability}%</span>
                      <span className="badge">Verified Prof {rec.subscores.verified_proficiency}%</span>
                    </div>
                  </div>
                </div>
                <button className="btn btn-primary" onClick={() => launchWorkspace(rec, idx)} disabled={creatingIdx === idx}>
                  <Rocket size={15} /> {creatingIdx === idx ? 'Launching...' : 'Form Team & Open Workspace'}
                </button>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1.6fr 1fr', gap: 18, alignItems: 'center' }}>
                <div className="grid-2">
                  {rec.members.map((m) => (
                    <div key={m.user_id} className="card-subtle">
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                        <strong>{m.name}</strong>
                        <span className="badge badge-primary">{m.suggested_role}</span>
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 8 }}>{m.headline}</div>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5, marginBottom: 6 }}>
                        {m.top_skills.map((s) => (
                          <span key={s.name} className={`badge ${s.verified_level > 0 ? 'badge-verified' : ''}`}>
                            {s.name} {s.verified_level > 0 ? `${s.verified_level}★` : `${s.self_rating}`}
                          </span>
                        ))}
                      </div>
                      <div style={{ fontSize: 11.5, color: 'var(--text-dim)' }}>
                        Lead: {m.leadership_preference} · UTC{m.timezone_offset >= 0 ? `+${m.timezone_offset}` : m.timezone_offset} · {m.availability_hours}h/wk
                      </div>
                    </div>
                  ))}
                </div>

                <div className="card-subtle" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10 }}>
                  <div style={{ fontSize: 12.5, fontWeight: 600 }}>Collective Track Coverage</div>
                  <TrackRadar trackCoverage={rec.track_coverage} size={200} />
                  <div style={{ width: '100%', fontSize: 12, color: 'var(--text-muted)' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
                      <Clock size={13} color="#10b981" /> <strong>{rec.overlap_window_utc}</strong> ({rec.utc_overlap_hours}h full-team sync)
                    </div>
                    {rec.rationale.map((r, i) => (
                      <div key={i} style={{ display: 'flex', gap: 6, marginBottom: 3 }}>
                        <CheckCircle2 size={13} color="#818cf8" style={{ flexShrink: 0, marginTop: 2 }} />
                        <span>{r}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
