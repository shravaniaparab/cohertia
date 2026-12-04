import { useCallback, useEffect, useState } from 'react';
import { Bell, BriefcaseBusiness, Compass, FolderKanban, House, MessageSquare, Settings2, ShieldCheck, UserRound, Users, Building2, LogOut } from 'lucide-react';
import { Account, Matching, Opportunity, Workspace } from './types';
import { ApiError, dates, go, label, request } from './api';
import { ActionLink, Brand, Empty, Notice, PageTitle, Resource, Skeleton, TextRow, useAction, useResource } from './components/UI';
import { AuthPage, Landing } from './pages/Public';
import { Onboarding, ProfilePage, Settings } from './pages/Profile';
import { Discover, Messages, MyTeam, Projects } from './pages/Collaboration';
import { EvidencePage, Opportunities, Recruiting, ReviewQueue } from './pages/Professional';
import { ChooseRole, OrganiserOverview, OrganiserReview, PendingWorkspace, RecruiterOverview, RoleAccess, RoleApplication, workspaceLabels } from './pages/RoleWorkspaces';
import { ChallengeDiscovery, ChallengeReview } from './pages/Challenges';
import { Judging, ManageEvent, NativeEvent, PartnershipPage, PartnershipReview, PublishNativeEvent } from './pages/Events';
import { CandidateOffers, RecruitmentPipeline } from './pages/RecruitmentPipeline';

const nav = [
  ['home','Home',House],['challenges','Discover challenges',Compass],['discover','Find teammates',Users],['team','My Team',Users],['projects','Projects',FolderKanban],
  ['evidence','Skill portfolio',ShieldCheck],['opportunities','Job opportunities',BriefcaseBusiness],['candidate-offers','Recruitment proposals',BriefcaseBusiness],['messages','Messages',MessageSquare],['notifications','Notifications',Bell],
  ['judging','Judging',ShieldCheck],['profile','Profile',UserRound],['settings','Settings',Settings2],
] as const;

function Home({ account }: { account: Account }) {
  const matching = useResource<Matching>('/matching');
  const workspace = useResource<Workspace>(matching.data?.team_id ? '/teams/'+matching.data.team_id+'/workspace' : null);
  const opportunities = useResource<Opportunity[]>('/recruitment/opportunities');
  const name = account.name.split(/\s+/)[0];
  return <>
    <PageTitle title={name ? 'Welcome, '+name : 'Welcome to Cohertia'} description="Here’s what’s happening with your team, projects, and opportunities."><ActionLink to="challenges" secondary>Discover challenges</ActionLink></PageTitle>
    <Resource resource={matching}>{state => {
      const pending = state.proposals.find(item => item.status==='pending');
      return state.team_id ? <>
        {pending && <section className="home-callout"><h2>Your team has an invitation to review</h2><ActionLink to="team">View proposal</ActionLink></section>}
        <Resource resource={workspace}>{data => <section className="home-callout"><h2>{data.team.project_title || data.team.name}</h2>
          <p>{data.team.project_summary || 'Set a shared objective and start planning your work.'}</p><ActionLink to="projects">Open project</ActionLink>
          {data.milestones.filter(item => item.status!=='completed').slice(0,3).map(item => <TextRow key={item.id} title={item.title} subtitle={'Target '+dates(item.target_date)}/>)}
          {data.activity.slice(0,3).map((item,index) => <TextRow key={index} title={item.title} subtitle={label(item.kind)+' · '+dates(item.created_at)}/>)}
        </section>}</Resource>
      </> : <section className="home-callout"><h2>{pending ? 'A team proposal is ready to review' : state.in_pool ? 'You’re in the matching pool' : 'Find people to build with'}</h2>
        <p>{pending ? 'See who’s included, why the team was suggested, and choose how to respond.' : state.in_pool ? 'Check for compatible teammates from Discover.' : 'When you’re ready, join matching with the preferences you saved during setup.'}</p>
        <ActionLink to="discover">{pending ? 'Review proposal' : 'Go to Discover'}</ActionLink></section>;
    }}</Resource>
    <section className="section"><div className="section-heading"><h2>Opportunities for you</h2><ActionLink to="opportunities" secondary>Browse opportunities</ActionLink></div>
      <Resource resource={opportunities}>{items => {
        const visible = items.filter(item => item.reasons.length).slice(0,3);
        return visible.length ? visible.map(item => <TextRow key={item.id} title={item.title} subtitle={item.org_name + (item.reasons.length ? ' · ' + item.reasons[0] : '')}/>)
          : <Empty title={items.length ? 'No listings match your preferences yet' : 'No opportunities published yet'}>{items.length ? 'You can browse all open listings or update your career preferences.' : 'Verified employers’ listings will appear as they are published.'}</Empty>;
      }}</Resource>
    </section>
  </>;
}

function Notifications({ mode }: { mode: Account['active_workspace'] }) {
  const resource = useResource<{id:string;message:string;kind:string;created_at:string;read_at:string|null}[]>('/notifications');
  const action = useAction();
  return <><PageTitle title="Notifications" description="Keep up with invitations, tasks, and account updates."/>
    <Resource resource={resource}>{items => items.length ? <>
      {items.some(item => !item.read_at) && <button className="secondary" disabled={action.pending} onClick={() => action.run(async () => { await request('/notifications/read','POST'); resource.reload(); },'Notifications marked as read.')}>Mark all as read</button>}
      <Notice {...action.notice}/>
      {items.map(item => <TextRow key={item.id} title={item.message} subtitle={dates(item.created_at)}>
        {!item.read_at && <span className="status">Unread</span>}
        {['proposal','team','offer'].includes(item.kind) && <a href="#team">My Team</a>}
        {item.kind==='task' && <a href="#projects">Projects</a>}
        {item.kind==='evidence' && <a href="#evidence">Skill evidence</a>}
        {item.kind==='individual_offer' && <a href={mode === 'recruiter' ? '#pipeline' : '#candidate-offers'}>Recruitment proposals</a>}
      </TextRow>)}
    </> : <Empty title="You’re all caught up">Important updates will appear here.</Empty>}</Resource>
  </>;
}

export function App() {
  const [route,setRoute] = useState(location.hash.slice(1));
  const [account,setAccount] = useState<Account|null>();
  const [error,setError] = useState('');
  const action = useAction();
  const reload = useCallback(async () => {
    try {
      const value = await request<Account>('/auth/me');
      setAccount(value); setError(''); return value;
    } catch (problem) {
      if (problem instanceof ApiError && problem.status===401) { setAccount(null); setError(''); return null; }
      setError(problem instanceof Error ? problem.message : 'Couldn’t load your session.');
      throw problem;
    }
  }, []);
  useEffect(() => {
    const handleHash = () => { setRoute(location.hash.slice(1)); window.scrollTo(0,0); };
    const expire = () => { void reload().catch(() => {}); };
    window.addEventListener('hashchange',handleHash);
    window.addEventListener('cohertia-session-ended',expire);
    void reload().catch(() => {});
    return () => {
      window.removeEventListener('hashchange',handleHash);
      window.removeEventListener('cohertia-session-ended',expire);
    };
  }, [reload]);

  useEffect(() => {
    if (!account) return;
    const renew = () => {
      if (account.expires_at !== account.session_max_expires_at && account.expires_at - Date.now()/1000 < 6*86400) void request('/auth/renew','POST').then(reload).catch(() => {});
    };
    renew();
    const timer = window.setInterval(renew, 20*60*1000);
    return () => clearInterval(timer);
  }, [account,reload]);

  const authRoute = ['login','register','verify','resend','forgot','reset','oauth-error','oauth-existing','oauth-email'].includes(route.split('/')[0]);
  if (route === 'partnerships') return <PartnershipPage/>;
  if (error && account===undefined) return <div className="narrow startup"><Brand/><Notice error={error}/><button className="secondary" onClick={() => void reload().catch(() => {})}>Try again</button></div>;
  if (account===undefined) return <div className="narrow startup"><Brand/><Skeleton/></div>;
  if (authRoute) return <AuthPage key={route} route={route} account={account} reload={reload}/>;
  if (!account) return route ? <AuthPage route="login" account={null} reload={reload}/> : <Landing/>;

  async function signOut() {
    await request('/auth/logout','POST');
    setAccount(null);
    go('');
  }

  if (!account.verified || !account.onboarded) return <div className="onboarding-shell">
    <header className="public-header"><Brand href="#home"/><button className="text-button" onClick={() => action.run(signOut)}>Sign out</button></header>
    <main className="onboarding-main" id="main"><Notice {...action.notice}/>{!account.verified ? <div className="narrow stack">
      <PageTitle title="Confirm your email" description={`Open the verification link sent to ${account.email}. You can confirm it here after opening the email.`}/>
      <button className="button" disabled={action.pending} onClick={() => action.run(async () => { await request('/auth/resend','POST',{email:account.email}); },'If verification is pending, a new link has been sent.')}>Send another link</button>
      <button className="secondary" onClick={() => action.run(reload,'Account status refreshed.')}>Check verification status</button>
    </div> : <ChooseRole account={account} reload={reload}/>}</main>
  </div>;

  const [path, query = ''] = route.split('?');
  const [page, record] = path.split('/');
  const current = page || 'home';
  const mode = account.active_workspace;
  const commonLinks = [['notifications','Notifications',Bell],['settings','Settings',Settings2]] as const;
  const overview = ['home','Overview',House] as const;
  const links = mode === 'builder' ? nav : mode === 'recruiter' ? [overview,['recruiting','Discover talent and teams',Users] as const,
    ['opportunities','Manage listings',BriefcaseBusiness] as const,['pipeline','Recruitment pipeline',FolderKanban] as const,...commonLinks] : mode === 'organiser' ? [overview,
    ['publish-event','Create event',Building2] as const,...commonLinks] : mode === 'reviewer' ? [overview,
    ['organiser-review','Organiser verification',ShieldCheck] as const,['challenge-review','External challenge review',Compass] as const,
    ['partnership-review','Partnership requests',Building2] as const,...commonLinks] : [overview,...commonLinks];
  const builderViews = {
    challenges:<ChallengeDiscovery key={query} teamId={new URLSearchParams(query).get('team')}/>, discover:<Discover account={account}/>, team:<MyTeam/>, projects:<Projects account={account}/>, messages:<Messages/>,
    opportunities:<Opportunities/>, 'candidate-offers':<CandidateOffers/>, evidence:<EvidencePage/>, profile:<ProfilePage onSaved={() => void reload().catch(() => {})}/>,
    integration:<ProfilePage integration onSaved={() => void reload().catch(() => {})}/>,
  };
  const settingsView = <><Settings account={account} reload={reload}/><RoleAccess account={account}/></>;
  let view = <PendingWorkspace account={account} reload={reload}/>;
  if (mode === 'builder') view = builderViews[current as keyof typeof builderViews] || <Home account={account}/>;
  if (mode === 'recruiter') view = current === 'recruiting' ? <Recruiting/> : current === 'opportunities' ? <Opportunities manage/> : current === 'pipeline' ? <RecruitmentPipeline/> : <RecruiterOverview/>;
  if (mode === 'organiser') view = current === 'publish-event' ? <PublishNativeEvent/> : current === 'manage-event' && record ? <ManageEvent key={record} id={record}/> : <OrganiserOverview/>;
  if (mode === 'reviewer') view = current === 'organiser-review' ? <OrganiserReview/> : current === 'challenge-review' ? <ChallengeReview/> : current === 'partnership-review' ? <PartnershipReview/> : <ReviewQueue/>;
  if (current === 'event' && record) view = <NativeEvent key={record} id={record}/>;
  if (current === 'judging') view = <Judging id={record}/>;
  if (current === 'candidate-offers') view = <CandidateOffers/>;
  if (current === 'notifications') view = <Notifications mode={mode}/>;
  if (current === 'settings') view = settingsView;
  if (current === 'setup-builder' && !account.builder_ready) view = <Onboarding reload={async () => {
    await request('/workspaces/active','PUT',{workspace:'builder'}); return reload();
  }}/>;
  if (current === 'setup-recruiter' && ['none','declined'].includes(account.recruiter_status)) view = <RoleApplication key="recruiter" role="recruiter" account={account} reload={reload}/>;
  if (current === 'setup-organiser' && ['none','declined'].includes(account.organiser_status)) view = <RoleApplication key="organiser" role="organiser" account={account} reload={reload}/>;
  return <div className="app-shell">
    <a className="skip-link" href="#main" onClick={event => { event.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to content</a>
    <header className="app-header"><Brand href="#home"/><div className="account-area">
      {account.available_workspaces.length > 1 ? <select aria-label="Active workspace" value={mode || ''} disabled={action.pending} onChange={event => {
        const workspace = event.target.value;
        void action.run(async () => { await request('/workspaces/active','PUT',{workspace}); await reload(); go('home'); });
      }}>{account.available_workspaces.map(workspace => <option key={workspace} value={workspace}>{workspaceLabels[workspace]}</option>)}</select>
        : <span>{account.name || account.email}</span>}
      <button className="icon-button" aria-label="Sign out" title="Sign out" onClick={() => action.run(signOut)}><LogOut size={18}/></button>
    </div></header>
    <div className="app-grid">
      <nav className="app-nav" aria-label="Workspace navigation">
        {links.map(([id,title,Icon]) => <a key={id} href={'#'+id} aria-current={current===id ? 'page' : undefined}><Icon size={18} aria-hidden="true"/><span>{title}</span></a>)}
      </nav>
      <main className="content" id="main" tabIndex={-1}><Notice {...action.notice}/>{view}</main>
    </div>
  </div>;
}

export default App;
