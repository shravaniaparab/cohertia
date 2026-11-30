import React, { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  UserCircle2,
  Users,
  FolderKanban,
  Trophy,
  ShieldCheck,
  Briefcase,
  Building2,
} from 'lucide-react';
import { api } from './api';
import { UserProfile } from './types';
import { OverviewPage } from './pages/OverviewPage';
import { ProfilePage } from './pages/ProfilePage';
import { TeamFormationPage } from './pages/TeamFormationPage';
import { WorkspacePage } from './pages/WorkspacePage';
import { HackathonsPage } from './pages/HackathonsPage';
import { VerificationPage } from './pages/VerificationPage';
import { JobsPage } from './pages/JobsPage';
import { RecruiterPage } from './pages/RecruiterPage';
import { PortfolioPage } from './pages/PortfolioPage';

const NAV_ITEMS = [
  { id: 'overview', label: 'Ecosystem Overview', icon: LayoutDashboard, section: 'Platform' },
  { id: 'profile', label: 'Dynamic Profile', icon: UserCircle2, section: 'Builder' },
  { id: 'formation', label: 'AI Team Formation', icon: Users, section: 'Builder' },
  { id: 'workspace', label: 'Team Workspace', icon: FolderKanban, section: 'Builder' },
  { id: 'hackathons', label: 'Hackathons & Ideas', icon: Trophy, section: 'Builder' },
  { id: 'verification', label: 'Verification & Trust', icon: ShieldCheck, section: 'Trust & AI' },
  { id: 'jobs', label: 'Job Matching', icon: Briefcase, section: 'Careers' },
  { id: 'recruiter', label: 'Recruiter & Team Hire', icon: Building2, section: 'Careers' },
];

export function App() {
  const [tab, setTab] = useState('overview');
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [activeUserId, setActiveUserId] = useState('usr_aarav');
  const [selectedTeamId, setSelectedTeamId] = useState('tm_verigrid');
  const [portfolioTarget, setPortfolioTarget] = useState<{ type: 'user' | 'team'; id: string } | null>(null);

  const loadUsers = async () => {
    const list = await api.listUsers();
    setUsers(list);
  };

  useEffect(() => {
    loadUsers().catch(console.error);
  }, []);

  const activeUser = users.find((u) => u.id === activeUserId);

  const navigate = (nextTab: string) => {
    setPortfolioTarget(null);
    setTab(nextTab);
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">C</div>
          <div>
            <div style={{ fontWeight: 800, fontSize: 17, letterSpacing: '-0.02em' }}>cohertia</div>
            <div style={{ fontSize: 11.5, color: 'var(--text-dim)' }}>Build · Prove · Get Hired</div>
          </div>
        </div>

        <div className="card-subtle" style={{ padding: 10 }}>
          <label className="field-label" style={{ marginBottom: 4 }}>Active Builder Persona</label>
          <select value={activeUserId} onChange={(e) => setActiveUserId(e.target.value)}>
            {users.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </select>
        </div>

        <div className="nav-list">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = !portfolioTarget && tab === item.id;
            return (
              <button
                key={item.id}
                className={`nav-btn ${isActive ? 'active' : ''}`}
                onClick={() => navigate(item.id)}
              >
                <Icon size={17} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>

        <div style={{ marginTop: 'auto', fontSize: 11.5, color: 'var(--text-dim)', padding: '8px 6px', borderTop: '1px solid var(--border)' }}>
          Explainable AI · Evidence-Backed · Consent-Gated Whole-Team Hiring
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div>
            <div style={{ fontSize: 12, color: 'var(--text-dim)' }}>COHERTIA ECOSYSTEM</div>
            <div style={{ fontWeight: 700, fontSize: 15 }}>
              {portfolioTarget
                ? `Evidence Portfolio (${portfolioTarget.type.toUpperCase()})`
                : NAV_ITEMS.find((n) => n.id === tab)?.label}
            </div>
          </div>
          <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
            {activeUser && (
              <span className="badge badge-primary">
                Signed in as {activeUser.name} · {activeUser.skills.filter((s) => s.verified_level > 0).length} verified skills
              </span>
            )}
          </div>
        </header>

        <main className="content">
          {portfolioTarget ? (
            <PortfolioPage target={portfolioTarget} onBack={() => setPortfolioTarget(null)} />
          ) : tab === 'overview' ? (
            <OverviewPage onNavigate={navigate} activeUserName={activeUser?.name || 'Builder'} />
          ) : tab === 'profile' ? (
            <ProfilePage
              activeUserId={activeUserId}
              onUserUpdated={loadUsers}
              onOpenPortfolio={(type, id) => setPortfolioTarget({ type, id })}
            />
          ) : tab === 'formation' ? (
            <TeamFormationPage
              activeUserId={activeUserId}
              onTeamCreated={(tid) => {
                setSelectedTeamId(tid);
                navigate('workspace');
              }}
            />
          ) : tab === 'workspace' ? (
            <WorkspacePage
              activeUserId={activeUserId}
              selectedTeamId={selectedTeamId}
              onSelectTeam={setSelectedTeamId}
              onOpenPortfolio={(type, id) => setPortfolioTarget({ type, id })}
            />
          ) : tab === 'hackathons' ? (
            <HackathonsPage onFormTeamForHackathon={() => navigate('formation')} />
          ) : tab === 'verification' ? (
            <VerificationPage activeUserId={activeUserId} onProfileMutated={loadUsers} />
          ) : tab === 'jobs' ? (
            <JobsPage activeUserId={activeUserId} onGoHackathons={() => navigate('hackathons')} />
          ) : (
            <RecruiterPage onOpenPortfolio={(type, id) => setPortfolioTarget({ type, id })} />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
