import React, { useEffect, useState } from 'react';
import { ArrowLeft, ShieldCheck, Globe, Award } from 'lucide-react';
import { api } from '../api';
import { GrowthTimelineChart } from '../components/SkillRadar';

interface PortfolioPageProps {
  target: { type: 'user' | 'team'; id: string };
  onBack: () => void;
}

export const PortfolioPage: React.FC<PortfolioPageProps> = ({ target, onBack }) => {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    if (target.type === 'user') {
      api.getUser(target.id, 'public').then(setData).catch(console.error);
    } else {
      api.getWorkspace(target.id).then(setData).catch(console.error);
    }
  }, [target]);

  if (!data) return <div className="card">Loading evidence-backed portfolio...</div>;

  if (target.type === 'user') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <button className="btn btn-sm" style={{ alignSelf: 'flex-start' }} onClick={onBack}>
          <ArrowLeft size={14} /> Back to Platform
        </button>

        <div className="card" style={{ borderColor: 'var(--border-strong)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
            <div>
              <div className="badge badge-verified" style={{ marginBottom: 8 }}>
                <ShieldCheck size={12} /> Cohertia Verified Evidence Portfolio
              </div>
              <h1 style={{ fontSize: 28 }}>{data.name}</h1>
              <div style={{ fontSize: 15, color: '#c7d2fe', marginTop: 4 }}>{data.headline}</div>
              <p style={{ color: 'var(--text-muted)', fontSize: 13.5, maxWidth: 740 }}>{data.bio}</p>
              <div style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
                <Globe size={13} style={{ verticalAlign: -2 }} /> {data.location} · Collaboration {Math.round(data.collaboration_score * 100)}% · Reliability {Math.round(data.reliability_score * 100)}%
              </div>
            </div>
            <div className="card-subtle" style={{ minWidth: 280 }}>
              <div style={{ fontWeight: 600, fontSize: 12.5, marginBottom: 6 }}>Career Ambition</div>
              <div style={{ fontSize: 13, color: 'var(--text-muted)' }}>{data.career_ambitions}</div>
            </div>
          </div>
        </div>

        <div className="grid-2">
          <div className="card">
            <h3 style={{ marginBottom: 10 }}>Verified Capabilities</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {(data.skills || []).map((s: any) => (
                <div key={s.name} className="card-subtle" style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span><strong>{s.name}</strong> ({s.track})</span>
                  {s.verified_level > 0 ? (
                    <span className="badge badge-verified">{s.verified_level}/5 · {Math.round(s.confidence * 100)}% conf</span>
                  ) : (
                    <span className="badge">Self-Reported {s.self_rating}/5</span>
                  )}
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <h3 style={{ marginBottom: 8 }}>Verified Growth Trajectory</h3>
            <GrowthTimelineChart history={data.skill_history || []} />
            <div style={{ marginTop: 12 }}>
              <h4 style={{ fontSize: 13.5, marginBottom: 6 }}><Award size={14} style={{ verticalAlign: -2 }} /> Achievements</h4>
              {(data.past_achievements || []).map((a: string) => (
                <div key={a} style={{ fontSize: 12.5, color: 'var(--text-muted)', marginBottom: 3 }}>• {a}</div>
              ))}
            </div>
          </div>
        </div>

        <div className="card">
          <h3 style={{ marginBottom: 10 }}>Evidence-Backed Contributions</h3>
          <div className="grid-2">
            {(data.evidence || []).map((ev: any) => (
              <div key={ev.id} className="card-subtle">
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 5 }}>
                  <span className="badge badge-primary">{ev.skill_name}</span>
                  <span className="badge badge-verified">{ev.quality_score}/5 ({Math.round(ev.confidence * 100)}% conf)</span>
                </div>
                <div style={{ fontWeight: 600 }}>{ev.title}</div>
                <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginTop: 3 }}>{ev.description}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  const team = data.team;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <button className="btn btn-sm" style={{ alignSelf: 'flex-start' }} onClick={onBack}>
        <ArrowLeft size={14} /> Back to Platform
      </button>
      <div className="card" style={{ borderColor: 'var(--border-strong)' }}>
        <div className="badge badge-verified" style={{ marginBottom: 8 }}>Verified Collective Team Portfolio</div>
        <h1 style={{ fontSize: 28 }}>{team.name}</h1>
        <div style={{ fontSize: 15, color: '#c7d2fe', marginTop: 4 }}>{team.project_title}</div>
        <p style={{ color: 'var(--text-muted)', fontSize: 13.5 }}>{team.project_summary}</p>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <span className="badge badge-verified">Collaboration {Math.round(team.collaboration_score * 100)}%</span>
          <span className="badge badge-primary">Delivery {Math.round(team.delivery_score * 100)}%</span>
          <span className="badge badge-cyan">{team.availability_status}</span>
        </div>
      </div>
      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginBottom: 10 }}>Team Members</h3>
          {team.members.map((m: any) => (
            <div key={m.user_id} className="card-subtle" style={{ marginBottom: 8 }}>
              <strong>{m.name}</strong> — <span className="badge badge-primary">{m.role_in_team}</span>
              <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 3 }}>{m.headline}</div>
            </div>
          ))}
        </div>
        <div className="card">
          <h3 style={{ marginBottom: 10 }}>Reproducible Project Submissions</h3>
          {(data.submissions || []).map((s: any) => (
            <div key={s.id} className="card-subtle" style={{ marginBottom: 8 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <strong>{s.title}</strong>
                <span className="badge badge-verified">Repro {Math.round(s.reproducibility_score * 100)}%</span>
              </div>
              <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginTop: 4 }}>{s.summary}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
