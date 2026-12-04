import { useCallback, useEffect, useState } from 'react';
import { Bell, BriefcaseBusiness, Compass, FolderKanban, House, MessageSquare, Settings2, ShieldCheck, UserRound, Users, Building2, LogOut } from 'lucide-react';
import { Account, Matching, Opportunity, Workspace } from './types';
import { ApiError, dates, go, label, request } from './api';
import { ActionLink, Brand, Empty, Notice, PageTitle, Resource, Skeleton, TextRow, useAction, useResource } from './components/UI';
import { AuthPage, Landing } from './pages/Public';
import { Onboarding, ProfilePage, Settings } from './pages/Profile';
import { Discover, Messages, MyTeam, Projects } from './pages/Collaboration';
import { EvidencePage, Opportunities, Recruiting, ReviewQueue } from './pages/Professional';

const nav = [
  ['home','Home',House],['discover','Discover',Compass],['team','My Team',Users],['projects','Projects',FolderKanban],
  ['opportunities','Opportunities',BriefcaseBusiness],['messages','Messages',MessageSquare],['notifications','Notifications',Bell],
  ['profile','Profile',UserRound],['settings','Settings',Settings2],
] as const;

function Home({ account }: { account: Account }) {
  const matching = useResource<Matching>('/matching');
  const workspace = useResource<Workspace>(matching.data?.team_id ? '/teams/'+matching.data.team_id+'/workspace' : null);
  const opportunities = useResource<Opportunity[]>('/recruitment/opportunities');
  const discovery = useResource<{candidates:{id:string;name:string}[];teams:{id:string;name:string}[]}>(account.recruiter_status==='approved' ? '/recruitment/discover' : null);
  const name = account.name.split(/\s+/)[0];
  return <>
    <PageTitle title={name ? 'Welcome, '+name : 'Welcome to Cohertia'} description={account.recruiter_status==='approved' ? 'Discover people and teams who have chosen to share their work.' : 'Here’s what’s happening with your team, projects, and opportunities.'}/>
    {account.recruiter_status==='approved' && <section className="section"><div className="section-heading"><h2>Recruiting</h2><ActionLink to="recruiting" secondary>Open recruiting</ActionLink></div>
      <Resource resource={discovery}>{items => items.candidates.length || items.teams.length ? <>
        {items.candidates.slice(0,3).map(item => <TextRow key={item.id} title={item.name} subtitle="Candidate"/>)}
        {items.teams.slice(0,3).map(item => <TextRow key={item.id} title={item.name} subtitle="Team"/>)}
      </> : <Empty title="No shared profiles or teams yet">Candidate and team evidence appears here after people opt in.</Empty>}</Resource></section>}
    {account.recruiter_status!=='approved' && <Resource resource={matching}>{state => {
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
    }}</Resource>}
    <section className="section"><div className="section-heading"><h2>{account.recruiter_status==='approved' ? 'Published opportunities' : 'Opportunities for you'}</h2><ActionLink to="opportunities" secondary>Browse opportunities</ActionLink></div>
      <Resource resource={opportunities}>{items => {
        const visible = (account.recruiter_status==='approved' ? items : items.filter(item => item.reasons.length)).slice(0,3);
        return visible.length ? visible.map(item => <TextRow key={item.id} title={item.title} subtitle={item.org_name + (item.reasons.length ? ' · ' + item.reasons[0] : '')}/>)
          : <Empty title={items.length ? 'No listings match your preferences yet' : 'No opportunities published yet'}>{items.length ? 'You can browse all open listings or update your career preferences.' : 'Verified employers’ listings will appear as they are published.'}</Empty>;
      }}</Resource>
    </section>
  </>;
}

function Notifications() {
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
    </div> : <Onboarding reload={reload}/>}</main>
  </div>;

  const current = route.startsWith('settings?') ? 'settings' : route || 'home';
  const view = current==='discover' ? <Discover account={account}/> : current==='team' ? <MyTeam/> : current==='projects' ? <Projects account={account}/> : current==='messages' ? <Messages/> :
    current==='opportunities' ? <Opportunities account={account}/> : current==='notifications' ? <Notifications/> : current==='profile' || current==='integration' ? <ProfilePage integration={current==='integration'} onSaved={() => void reload().catch(() => {})}/> :
    current==='settings' ? <Settings account={account} reload={reload}/> : current==='evidence' ? <EvidencePage/> : current==='recruiting' && account.recruiter_status==='approved' ? <Recruiting/> :
    current==='reviews' && account.reviewer ? <ReviewQueue/> : <Home account={account}/>;
  const links = [...nav, ...(account.recruiter_status==='approved' ? [['recruiting','Recruiting',Building2] as const] : []), ...(account.reviewer ? [['reviews','Reviews',ShieldCheck] as const] : [])];
  return <div className="app-shell">
    <a className="skip-link" href="#main" onClick={event => { event.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to content</a>
    <header className="app-header"><Brand href="#home"/><div className="account-area"><span>{account.name || account.email}</span><button className="icon-button" aria-label="Sign out" title="Sign out" onClick={() => action.run(signOut)}><LogOut size={18}/></button></div></header>
    <div className="app-grid">
      <nav className="app-nav" aria-label="Workspace navigation">
        {links.map(([id,title,Icon]) => <a key={id} href={'#'+id} aria-current={current===id ? 'page' : undefined}><Icon size={18} aria-hidden="true"/><span>{title}</span></a>)}
      </nav>
      <main className="content" id="main" tabIndex={-1}><Notice {...action.notice}/>{view}</main>
    </div>
  </div>;
}

export default App;
