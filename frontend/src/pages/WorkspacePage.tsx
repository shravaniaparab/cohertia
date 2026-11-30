import React, { useEffect, useState } from 'react';
import { CheckSquare, MessageSquare, FileText, Flag, Send, Star, Share2, ShieldAlert, Check, X } from 'lucide-react';
import { api } from '../api';
import { Team } from '../types';

interface WorkspacePageProps {
  activeUserId: string;
  selectedTeamId: string;
  onSelectTeam: (id: string) => void;
  onOpenPortfolio: (type: 'user' | 'team', id: string) => void;
}

export const WorkspacePage: React.FC<WorkspacePageProps> = ({
  activeUserId,
  selectedTeamId,
  onSelectTeam,
  onOpenPortfolio,
}) => {
  const [teams, setTeams] = useState<Team[]>([]);
  const [ws, setWs] = useState<any>(null);
  const [subTab, setSubTab] = useState<'tasks' | 'chat' | 'docs' | 'submit' | 'peers'>('tasks');

  const [newTask, setNewTask] = useState({ title: '', category: 'engineering', assignee_id: activeUserId, complexity: 3 });
  const [msgText, setMsgText] = useState('');
  const [docForm, setDocForm] = useState({ title: '', content: '' });
  const [subForm, setSubForm] = useState({ title: '', summary: '', repo_url: '', demo_url: '', has_readme: true, has_tests: true, has_dockerfile_or_setup: true });
  const [peerForm, setPeerForm] = useState({ evaluatee_id: '', technical_rating: 5, collaboration_rating: 5, non_coding_rating: 5, communication_rating: 5, feedback: '' });
  const [banner, setBanner] = useState('');

  const loadTeams = async () => {
    const t = await api.listTeams();
    setTeams(t);
    if (!selectedTeamId && t.length > 0) onSelectTeam(t[0].id);
  };

  const loadWorkspace = async (tid: string) => {
    if (!tid) return;
    const data = await api.getWorkspace(tid);
    setWs(data);
    const otherMember = data.team.members.find((m: any) => m.user_id !== activeUserId);
    if (otherMember) setPeerForm((f) => ({ ...f, evaluatee_id: otherMember.user_id }));
  };

  useEffect(() => {
    loadTeams().catch(console.error);
  }, []);

  useEffect(() => {
    if (selectedTeamId) loadWorkspace(selectedTeamId).catch(console.error);
  }, [selectedTeamId]);

  const handleAddTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTask.title.trim()) return;
    await api.addTask(selectedTeamId, newTask);
    setNewTask({ ...newTask, title: '' });
    await loadWorkspace(selectedTeamId);
  };

  const cycleTaskStatus = async (task: any) => {
    const order = ['todo', 'in_progress', 'review', 'done'];
    const next = order[(order.indexOf(task.status) + 1) % order.length];
    await api.updateTask(selectedTeamId, task.id, { status: next });
    if (next === 'done') setBanner('Task completed — assignee reliability score recalculated!');
    await loadWorkspace(selectedTeamId);
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!msgText.trim()) return;
    await api.postMessage(selectedTeamId, { sender_id: activeUserId, channel: 'general', content: msgText });
    setMsgText('');
    await loadWorkspace(selectedTeamId);
  };

  const handleSaveDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!docForm.title.trim()) return;
    await api.upsertDoc(selectedTeamId, { ...docForm, author_id: activeUserId });
    setDocForm({ title: '', content: '' });
    setBanner('Documentation saved to team workspace.');
    await loadWorkspace(selectedTeamId);
  };

  const handleSubmission = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.submitProject(selectedTeamId, { ...subForm, hackathon_id: ws?.team?.hackathon_id });
    setBanner('Project submission recorded with reproducibility & functionality scores!');
    await loadWorkspace(selectedTeamId);
  };

  const handlePeerEval = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!peerForm.evaluatee_id || !peerForm.feedback.trim()) return;
    await api.submitPeerEval(selectedTeamId, { ...peerForm, evaluator_id: activeUserId });
    setPeerForm({ ...peerForm, feedback: '' });
    setBanner('Peer evaluation recorded — evaluatee dynamic profile updated!');
    await loadWorkspace(selectedTeamId);
  };

  const handleConsent = async (offerId: string, decision: 'approved' | 'declined') => {
    await api.respondTeamConsent(offerId, { user_id: activeUserId, decision });
    setBanner(`Recorded your ${decision} consent decision on whole-team offer.`);
    await loadWorkspace(selectedTeamId);
  };

  if (!ws) return <div className="card">Loading team workspace...</div>;
  const team: Team = ws.team;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 14, alignItems: 'center' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 6 }}>
            <select style={{ width: 'auto', fontWeight: 700 }} value={selectedTeamId} onChange={(e) => onSelectTeam(e.target.value)}>
              {teams.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
            <span className="badge badge-verified">Collab {Math.round(team.collaboration_score * 100)}%</span>
            <span className="badge badge-primary">Delivery {Math.round(team.delivery_score * 100)}%</span>
          </div>
          <div style={{ fontSize: 16, fontWeight: 700 }}>{team.project_title}</div>
          <div style={{ fontSize: 13, color: 'var(--text-muted)', marginTop: 3 }}>{team.project_summary}</div>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button className="btn btn-primary" onClick={() => onOpenPortfolio('team', team.id)}>
            <Share2 size={14} /> Shareable Team Portfolio
          </button>
        </div>
      </div>

      {banner && <div className="badge badge-cyan" style={{ alignSelf: 'flex-start', padding: '7px 12px' }}>{banner}</div>}

      {/* Consent-Gated Whole-Team Recruitment Offers */}
      {ws.recruitment_offers?.length > 0 && (
        <div className="card" style={{ borderColor: 'rgba(16, 185, 129, 0.4)', background: 'rgba(16, 185, 129, 0.06)' }}>
          <h3 style={{ marginBottom: 10, display: 'flex', alignItems: 'center', gap: 8 }}>
            <ShieldAlert size={17} color="#10b981" /> Consent-Gated Whole-Team Recruitment Offers
          </h3>
          {ws.recruitment_offers.map((off: any) => {
            const myConsent = off.member_consents?.[activeUserId];
            return (
              <div key={off.id} className="card-subtle" style={{ marginBottom: 8 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
                  <div>
                    <strong>{off.org_name}</strong> — {off.title} <span className="badge badge-primary">{off.compensation}</span>
                    <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginTop: 4 }}>{off.message}</div>
                  </div>
                  <span className={`badge ${off.status === 'all_members_consented' ? 'badge-verified' : 'badge-warn'}`}>
                    {off.status}
                  </span>
                </div>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 10, alignItems: 'center' }}>
                  {Object.entries(off.member_consents || {}).map(([uid, info]: [string, any]) => (
                    <span
                      key={uid}
                      className={`badge ${info.decision === 'approved' ? 'badge-verified' : info.decision === 'declined' ? 'badge-danger' : 'badge-warn'}`}
                    >
                      {info.name}: {info.decision}
                    </span>
                  ))}
                  {myConsent && myConsent.decision === 'pending' && (
                    <div style={{ display: 'flex', gap: 6, marginLeft: 'auto' }}>
                      <button className="btn btn-accent btn-sm" onClick={() => handleConsent(off.id, 'approved')}>
                        <Check size={13} /> Consent as Active User
                      </button>
                      <button className="btn btn-danger btn-sm" onClick={() => handleConsent(off.id, 'declined')}>
                        <X size={13} /> Decline
                      </button>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Team Members & Milestones */}
      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginBottom: 10 }}>Team Roster &amp; Track Ownership</h3>
          <div className="grid-2">
            {team.members.map((m) => (
              <div key={m.user_id} className="card-subtle">
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                  <strong>{m.name}</strong>
                  <span className="badge badge-primary">{m.role_in_team}</span>
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>{m.headline}</div>
              </div>
            ))}
          </div>
        </div>
        <div className="card">
          <h3 style={{ marginBottom: 10 }}>Milestones &amp; Delivery Progress</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {ws.milestones.map((ms: any) => (
              <div key={ms.id} className="card-subtle">
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 4 }}>
                  <strong>{ms.title}</strong>
                  <span className="mono">{ms.progress_pct}% · due {ms.target_date}</span>
                </div>
                <div className="progress-track">
                  <div className="progress-fill" style={{ width: `${ms.progress_pct}%` }} />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Workspace Sub-Navigation */}
      <div className="pill-tabs">
        <button className={`pill-tab ${subTab === 'tasks' ? 'active' : ''}`} onClick={() => setSubTab('tasks')}>
          <CheckSquare size={13} style={{ verticalAlign: -2 }} /> Tasks ({ws.tasks.length})
        </button>
        <button className={`pill-tab ${subTab === 'chat' ? 'active' : ''}`} onClick={() => setSubTab('chat')}>
          <MessageSquare size={13} style={{ verticalAlign: -2 }} /> Team Feed ({ws.messages.length})
        </button>
        <button className={`pill-tab ${subTab === 'docs' ? 'active' : ''}`} onClick={() => setSubTab('docs')}>
          <FileText size={13} style={{ verticalAlign: -2 }} /> Docs ({ws.docs.length})
        </button>
        <button className={`pill-tab ${subTab === 'submit' ? 'active' : ''}`} onClick={() => setSubTab('submit')}>
          <Flag size={13} style={{ verticalAlign: -2 }} /> GitHub &amp; Submissions ({ws.submissions.length})
        </button>
        <button className={`pill-tab ${subTab === 'peers' ? 'active' : ''}`} onClick={() => setSubTab('peers')}>
          <Star size={13} style={{ verticalAlign: -2 }} /> Peer Evaluations ({ws.peer_evaluations.length})
        </button>
      </div>

      {subTab === 'tasks' && (
        <div className="card">
          <form onSubmit={handleAddTask} style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr auto', gap: 8, marginBottom: 14 }}>
            <input placeholder="New coding or non-coding task..." value={newTask.title} onChange={(e) => setNewTask({ ...newTask, title: e.target.value })} />
            <select value={newTask.category} onChange={(e) => setNewTask({ ...newTask, category: e.target.value })}>
              <option value="engineering">engineering</option>
              <option value="ai_ml">ai_ml</option>
              <option value="design_ux">design_ux</option>
              <option value="product_research">product_research</option>
              <option value="documentation">documentation</option>
              <option value="qa_reproducibility">qa_reproducibility</option>
              <option value="pitch">pitch</option>
            </select>
            <select value={newTask.assignee_id} onChange={(e) => setNewTask({ ...newTask, assignee_id: e.target.value })}>
              {team.members.map((m) => (
                <option key={m.user_id} value={m.user_id}>{m.name}</option>
              ))}
            </select>
            <button className="btn btn-primary" type="submit">Add Task</button>
          </form>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {ws.tasks.map((t: any) => (
              <div key={t.id} className="card-subtle" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: 13.5 }}>{t.title}</div>
                  <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                    Category: {t.category} · Complexity {t.complexity}/5 · Assignee: {team.members.find((m) => m.user_id === t.assignee_id)?.name || t.assignee_id}
                  </div>
                </div>
                <button className={`btn btn-sm ${t.status === 'done' ? 'btn-accent' : ''}`} onClick={() => cycleTaskStatus(t)}>
                  {t.status} (click to advance)
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === 'chat' && (
        <div className="card">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 14, maxHeight: 320, overflowY: 'auto' }}>
            {ws.messages.map((m: any) => (
              <div key={m.id} className="card-subtle">
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, marginBottom: 4 }}>
                  <strong>{m.sender_name}</strong>
                  <span className="badge">{m.channel}</span>
                </div>
                <div style={{ fontSize: 13.5 }}>{m.content}</div>
              </div>
            ))}
          </div>
          <form onSubmit={handleSendMessage} style={{ display: 'flex', gap: 8 }}>
            <input placeholder="Post update to team workspace..." value={msgText} onChange={(e) => setMsgText(e.target.value)} />
            <button className="btn btn-primary" type="submit"><Send size={14} /> Send</button>
          </form>
        </div>
      )}

      {subTab === 'docs' && (
        <div className="grid-2">
          <div className="card">
            <h3 style={{ marginBottom: 10 }}>Workspace Documentation</h3>
            {ws.docs.map((d: any) => (
              <div key={d.id} className="card-subtle" style={{ marginBottom: 10 }}>
                <div style={{ fontWeight: 700, marginBottom: 6 }}>{d.title}</div>
                <pre style={{ whiteSpace: 'pre-wrap', fontSize: 12.5, color: 'var(--text-muted)', margin: 0 }}>{d.content}</pre>
              </div>
            ))}
          </div>
          <form className="card" onSubmit={handleSaveDoc} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <h3>Add Architecture / Design Note</h3>
            <input placeholder="Document title" value={docForm.title} onChange={(e) => setDocForm({ ...docForm, title: e.target.value })} />
            <textarea rows={5} placeholder="Markdown notes..." value={docForm.content} onChange={(e) => setDocForm({ ...docForm, content: e.target.value })} />
            <button className="btn btn-primary" type="submit">Save Document</button>
          </form>
        </div>
      )}

      {subTab === 'submit' && (
        <div className="grid-2">
          <div className="card">
            <h3 style={{ marginBottom: 10 }}>Submitted Builds &amp; Reproducibility</h3>
            <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginBottom: 10 }}>
              GitHub Repo: <span className="mono">{team.github_repo}</span>
            </div>
            {ws.submissions.map((s: any) => (
              <div key={s.id} className="card-subtle" style={{ marginBottom: 10 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                  <strong>{s.title}</strong>
                  <span className="badge badge-verified">Repro {Math.round(s.reproducibility_score * 100)}%</span>
                </div>
                <div style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>{s.summary}</div>
              </div>
            ))}
          </div>
          <form className="card" onSubmit={handleSubmission} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <h3>Submit Project / Milestone Release</h3>
            <input required placeholder="Submission title" value={subForm.title} onChange={(e) => setSubForm({ ...subForm, title: e.target.value })} />
            <textarea required rows={3} placeholder="Summary & measurable impact" value={subForm.summary} onChange={(e) => setSubForm({ ...subForm, summary: e.target.value })} />
            <input required placeholder="GitHub repo URL" value={subForm.repo_url} onChange={(e) => setSubForm({ ...subForm, repo_url: e.target.value })} />
            <input placeholder="Live demo URL" value={subForm.demo_url} onChange={(e) => setSubForm({ ...subForm, demo_url: e.target.value })} />
            <div style={{ display: 'flex', gap: 14, fontSize: 12.5 }}>
              <label style={{ display: 'flex', gap: 6, alignItems: 'center' }}><input type="checkbox" style={{ width: 'auto' }} checked={subForm.has_readme} onChange={(e) => setSubForm({ ...subForm, has_readme: e.target.checked })} /> README</label>
              <label style={{ display: 'flex', gap: 6, alignItems: 'center' }}><input type="checkbox" style={{ width: 'auto' }} checked={subForm.has_tests} onChange={(e) => setSubForm({ ...subForm, has_tests: e.target.checked })} /> Tests</label>
              <label style={{ display: 'flex', gap: 6, alignItems: 'center' }}><input type="checkbox" style={{ width: 'auto' }} checked={subForm.has_dockerfile_or_setup} onChange={(e) => setSubForm({ ...subForm, has_dockerfile_or_setup: e.target.checked })} /> Reproducible Setup</label>
            </div>
            <button className="btn btn-primary" type="submit">Submit Build</button>
          </form>
        </div>
      )}

      {subTab === 'peers' && (
        <div className="grid-2">
          <div className="card">
            <h3 style={{ marginBottom: 10 }}>Peer Evaluations (Coding &amp; Non-Coding)</h3>
            {ws.peer_evaluations.map((pe: any) => (
              <div key={pe.id} className="card-subtle" style={{ marginBottom: 8 }}>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 5 }}>
                  <span className="badge badge-primary">Tech {pe.technical_rating}/5</span>
                  <span className="badge badge-verified">Collab {pe.collaboration_rating}/5</span>
                  <span className="badge badge-cyan">Non-Coding {pe.non_coding_rating}/5</span>
                </div>
                <div style={{ fontSize: 13 }}>{pe.feedback}</div>
              </div>
            ))}
          </div>
          <form className="card" onSubmit={handlePeerEval} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <h3>Submit Peer Evaluation</h3>
            <select value={peerForm.evaluatee_id} onChange={(e) => setPeerForm({ ...peerForm, evaluatee_id: e.target.value })}>
              {team.members.filter((m) => m.user_id !== activeUserId).map((m) => (
                <option key={m.user_id} value={m.user_id}>{m.name} ({m.role_in_team})</option>
              ))}
            </select>
            <div className="grid-2">
              <div><label className="field-label">Technical (1-5)</label><input type="number" min="1" max="5" step="0.5" value={peerForm.technical_rating} onChange={(e) => setPeerForm({ ...peerForm, technical_rating: Number(e.target.value) })} /></div>
              <div><label className="field-label">Collaboration (1-5)</label><input type="number" min="1" max="5" step="0.5" value={peerForm.collaboration_rating} onChange={(e) => setPeerForm({ ...peerForm, collaboration_rating: Number(e.target.value) })} /></div>
              <div><label className="field-label">Non-Coding Impact (1-5)</label><input type="number" min="1" max="5" step="0.5" value={peerForm.non_coding_rating} onChange={(e) => setPeerForm({ ...peerForm, non_coding_rating: Number(e.target.value) })} /></div>
              <div><label className="field-label">Communication (1-5)</label><input type="number" min="1" max="5" step="0.5" value={peerForm.communication_rating} onChange={(e) => setPeerForm({ ...peerForm, communication_rating: Number(e.target.value) })} /></div>
            </div>
            <textarea required rows={3} placeholder="Specific evidence-based peer feedback..." value={peerForm.feedback} onChange={(e) => setPeerForm({ ...peerForm, feedback: e.target.value })} />
            <button className="btn btn-primary" type="submit">Submit Peer Evaluation</button>
          </form>
        </div>
      )}
    </div>
  );
};
