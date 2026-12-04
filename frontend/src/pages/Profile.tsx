import { useState } from 'react';
import { Github } from 'lucide-react';
import { dates, go, label, request, split } from '../api';
import { Account, Profile, Skill } from '../types';
import { ActionLink, Area, Confirm, Empty, Field, Form, Notice, PageTitle, Resource, Select, TextRow, optional, str, useAction, useResource } from '../components/UI';

const sectionNames = ['roles','personal','skills','integration','collaboration','career'] as const;
type Section = typeof sectionNames[number];
const headings: Record<Section,string> = { roles:'How do you want to participate?', personal:'Introduce yourself', skills:'Add your skills and interests', integration:'Connect your professional accounts', collaboration:'How do you like to work?', career:'What opportunities interest you?' };
const descriptions: Record<Section,string> = {
  roles:'Choose any roles that describe how you’ll use Cohertia.', personal:'Give potential collaborators a sense of who you are and what you do.',
  skills:'List what you can contribute and what you’d like to learn.', integration:'Connect GitHub or add links to your work. You can do this later.',
  collaboration:'These preferences help Cohertia suggest teammates whose schedules and goals fit yours.',
  career:'Share the kinds of roles you’d like to see. This step is optional.',
};
const roles = [['student','Student'],['developer','Developer or professional'],['designer','Designer'],['researcher','Researcher'],['recruiter','Recruiter'],['organiser','Organisation or hackathon organiser']] as const;
const tracks = [['backend','Backend'],['frontend','Frontend'],['ai_ml','Data and AI'],['product_design','Product and design'],['devops_security','Infrastructure and security'],['leadership_ops','Leadership and operations']] as const;
const proficiency = [['learning','Learning'],['practising','Practising'],['experienced','Experienced'],['advanced','Advanced']] as const;
const priorities = [['primary','Primary'],['secondary','Secondary']] as const;
export const employment = [['full_time','Full-time'],['internship','Internship'],['remote','Remote'],['international','International'],['research','Research'],['freelance','Freelance']] as const;
const catalog = ['Python','JavaScript','TypeScript','React','HTML','CSS','Vue','Node.js','Java','Kotlin','Swift','Ruby','Go','Rust','C++','C#','SQL','PostgreSQL','Data analysis','Machine learning','PyTorch','Research methods','Figma','UI design','UX research','Accessibility','Technical writing','Docker','Kubernetes','AWS','Quality assurance','Product management','Project management','Community management'];

function SkillEditor({ skills, update }: { skills: Skill[]; update: (skills: Skill[]) => void }) {
  const [name,setName] = useState('');
  const [track,setTrack] = useState('backend');
  const [level,setLevel] = useState('practising');
  const [priority,setPriority] = useState('primary');
  const [error,setError] = useState('');
  function add() {
    const value = name.trim();
    if (!value || skills.some(item => item.name.toLowerCase() === value.toLowerCase())) {
      setError('Enter a skill you haven’t added yet.'); return;
    }
    update([...skills,{name:value,track,proficiency:level,priority}]); setName(''); setError('');
  }
  return <div className="stack">
    <div className="form-grid">
      <label className="field"><span>Search or enter a skill</span><input list="known-skills" value={name} maxLength={100}
        onChange={event => setName(event.target.value)} onKeyDown={event => { if(event.key === 'Enter') { event.preventDefault(); add(); } }}/></label>
      <datalist id="known-skills">{catalog.map(skill => <option key={skill} value={skill}/>)}</datalist>
      {([[track,setTrack,tracks,'Skill area'],[level,setLevel,proficiency,'Self-reported proficiency'],[priority,setPriority,priorities,'Priority']] as const).map(([value,set,choices,title]) =>
        <div className="field" key={title}><label htmlFor={'skill-'+title.replace(/[^a-z]/gi,'-')}>{title}</label>
          <select id={'skill-'+title.replace(/[^a-z]/gi,'-')} value={value} onChange={event => set(event.target.value)}>{choices.map(([id,text]) => <option value={id} key={id}>{text}</option>)}</select></div>)}
    </div>
    <button className="secondary" type="button" onClick={add} disabled={skills.length >= 40}>Add skill</button>
    <Notice error={error}/>
    {skills.map((skill,index) => <TextRow key={skill.name} title={skill.name} subtitle={label(skill.priority) + ' · ' + skill.proficiency}>
      <button type="button" className="text-button" aria-label={'Remove ' + skill.name} onClick={() => update(skills.filter((_,i) => i !== index))}>Remove</button>
    </TextRow>)}
  </div>;
}

function GithubConnection({ profile, onUpdate }: { profile: Profile; onUpdate: (profile: Profile) => void }) {
  const providers = useResource<Record<string,boolean>>('/auth/providers');
  const action = useAction();
  const github = profile.integrations.github;
  return <section className="integration">
    <h3><Github size={20}/> GitHub</h3>
    {github ? <>
      <p>Connected account {github.url ? <a href={github.url} target="_blank" rel="noreferrer">@{github.username}</a> : github.username}</p>
      {github.sync_error && <Notice error="GitHub activity is unavailable right now. Reconnect to retry."/>}
      {github.fetched_at && <p className="muted">Public activity last retrieved {dates(github.fetched_at)}.</p>}
      {github.languages?.length ? <p>Repository languages · {github.languages.join(', ')}</p> : null}
      {github.repositories?.length ? <details><summary>Public repositories</summary><ul>{github.repositories.map(repo => <li key={repo.url}><a href={repo.url} target="_blank" rel="noreferrer">{repo.name}</a> {repo.language && ' · ' + repo.language}</li>)}</ul></details> : null}
      {github.recent_public_events && <p className="muted">Recent public events recorded by GitHub · {Object.values(github.recent_public_events).reduce((total,value) => total+value,0)}</p>}
      <p className="muted">{github.limitations || 'Account ownership establishes the connection. Skill evidence is reviewed separately.'}</p>
    </> : <p>Authorize access to your public repository and activity information.</p>}
    <div className="actions">
      {providers.data?.github ? <a className="button secondary" href="/api/auth/oauth/github/start?connect=true">{github ? 'Refresh GitHub data' : 'Connect GitHub'}</a>
        : <span className="muted">{providers.error || (providers.data ? 'GitHub authorization is unavailable on this instance.' : 'Checking GitHub availability…')}</span>}
      {github && <button className="text-button" disabled={action.pending} onClick={() => action.run(async () => onUpdate(await request('/users/me/integrations/github','DELETE')),'GitHub disconnected.')}>Disconnect</button>}
    </div>
    <Notice {...action.notice}/>
  </section>;
}

function TimeZoneField({ value }: { value: string }) {
  const zones = useResource<{id:string; label:string}[]>('/users/timezones');
  return <label className="field"><span>Time zone</span>
    <input name="timezone" list="time-zones" defaultValue={value} required/>
    <datalist id="time-zones">{zones.data?.map(zone => <option key={zone.id} value={zone.id}>{zone.label}</option>)}</datalist>
    {zones.error && <small>Suggestions are unavailable. You can enter your time zone manually.</small>}
  </label>;
}

function SectionForm({ section, profile, onUpdate, advance }: { section: Section; profile: Profile; onUpdate:(profile:Profile)=>void; advance?: boolean }) {
  const data = profile.details[section] || {};
  const [skills,setSkills] = useState<Skill[]>(data.skills || []);
  const skip = useAction();
  const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  async function submit(fields: FormData) {
    let value: unknown;
    if (section === 'roles') value = { roles: fields.getAll('roles') };
    else if (section === 'personal') value = { name:str(fields,'name'), headline:str(fields,'headline'), bio:str(fields,'bio'),
      country:str(fields,'country'), timezone:str(fields,'timezone'), education:str(fields,'education'),
      experience:str(fields,'experience'), experience_years:Number(str(fields,'experience_years')), languages:split(str(fields,'languages')),
      portfolio:split(str(fields,'portfolio')), picture:optional(fields,'picture') };
    else if (section === 'skills') value = { skills, interests:split(str(fields,'interests')), domains:split(str(fields,'domains')),
      learning:split(str(fields,'learning')), previous_experience:str(fields,'previous_experience') };
    else if (section === 'integration') value = { linkedin:optional(fields,'linkedin'), portfolio:optional(fields,'portfolio') };
    else if (section === 'collaboration') value = { hours:Number(str(fields,'hours')), team_size:Number(str(fields,'team_size')),
      communication:str(fields,'communication'), commitment:str(fields,'commitment'), experience_level:str(fields,'experience_level'),
      goal:str(fields,'goal'), working_hours:str(fields,'start')+'-'+str(fields,'end'), working_style:str(fields,'working_style'),
      leadership:str(fields,'leadership'), collaboration:str(fields,'collaboration') };
    else value = { looking_for:fields.getAll('looking_for'), preferred_roles:split(str(fields,'preferred_roles')),
      preferred_locations:split(str(fields,'preferred_locations')), min_salary_usd:optional(fields,'min_salary_usd') ? Number(str(fields,'min_salary_usd')) : null };
    onUpdate(await request<Profile>('/users/me/onboarding/'+section,'PUT',value));
  }
  return <div className="stack">
    {section === 'integration' && <GithubConnection profile={profile} onUpdate={onUpdate}/>}
    <Form submit={submit} button={advance ? 'Save and continue' : 'Save changes'} success="Saved.">
      {section === 'roles' && <div className="check-grid">{roles.map(([id,text]) => <label className="check" key={id}><input type="checkbox" name="roles" value={id} defaultChecked={profile.roles.includes(id)}/>{text}</label>)}</div>}
      {section === 'personal' && <>
        <div className="form-grid">
          <Field name="name" label="Full name" value={data.name} required autoComplete="name" max={100}/>
          <Field name="headline" label="Professional headline" value={data.headline} required max={100}/>
          <Field name="country" label="Country" value={data.country} autoComplete="country-name"/>
          <TimeZoneField value={data.timezone || timeZone}/>
          <Field name="picture" label="Profile picture URL" value={data.picture || ''} type="url" max={500}/>
          <Field name="languages" label="Languages, separated by commas" value={data.languages?.join(', ')}/>
          <Field name="experience_years" label="Years of experience" value={data.experience_years} type="number" min={0} max={80} step="0.5"/>
          <Field name="portfolio" label="Portfolio links, separated by commas" value={data.portfolio?.join(', ')} max={1000}/>
        </div><Area name="bio" label="Short biography" value={data.bio}/><Area name="education" label="Education" value={data.education} max={1600}/><Area name="experience" label="Professional experience" value={data.experience} max={1600}/>
      </>}
      {section === 'skills' && <>
        <SkillEditor skills={skills} update={setSkills}/>
        <div className="form-grid"><Field name="interests" label="Technical interests, separated by commas" value={data.interests?.join(', ')}/>
          <Field name="domains" label="Preferred project domains" value={data.domains?.join(', ')}/>
          <Field name="learning" label="Skills you’d like to learn" value={data.learning?.join(', ')}/>
        </div><Area name="previous_experience" label="Previous experience" value={data.previous_experience} max={1600}/>
      </>}
      {section === 'integration' && <div className="form-grid">
        <Field name="linkedin" label="LinkedIn URL" type="url" value={data.linkedin || ''} max={500}/>
        <Field name="portfolio" label="Portfolio URL" type="url" value={data.portfolio || ''} max={500}/>
      </div>}
      {section === 'collaboration' && <div className="form-grid">
        <Field name="hours" label="Available hours per week" type="number" value={data.hours} min={1} max={80} required/>
        <Select name="team_size" label="Preferred team size" value={data.team_size || 3} choices={['2','3','4','5','6'].map(size => [size,size])}/>
        <Select name="communication" label="Communication preference" value={data.communication} choices={ [['balanced','Mix of written updates and calls'],['async_structured','Mostly asynchronous'],['sync_collaborative','Mostly live collaboration']] }/>
        <Select name="commitment" label="Project commitment" value={data.commitment || 'flexible'} choices={ [['short_project','Short project or hackathon'],['ongoing','Ongoing project'],['flexible','Flexible']] }/>
        <Select name="experience_level" label="Collaboration experience" value={data.experience_level} choices={ [['new_to_projects','New to team projects'],['some_projects','Some team projects'],['experienced','Experienced']] }/>
        <Select name="goal" label="Primary goal" value={data.goal} choices={ [['learn','Learn'],['compete','Compete'],['build','Build a project'],['flexible','Open to any']] }/>
        <Field name="start" label="Working hours start (local)" type="time" value={data.working_hours?.split('-')[0]} required/>
        <Field name="end" label="Working hours end (local)" type="time" value={data.working_hours?.split('-')[1]} required/>
        <Select name="working_style" label="Working style" value={data.working_style || 'rapid_iteration'} choices={ [['deep_focus','Deep focus'],['rapid_iteration','Iterate quickly'],['research_driven','Research-driven'],['user_centric','User-centred']] }/>
        <Select name="leadership" label="Preferred responsibility" value={data.leadership || 'specialist'} choices={ [['specialist','Contributor'],['lead','Lead'],['co_lead','Co-lead'],['facilitator','Facilitator']] }/>
        <Select name="collaboration" label="Collaboration style" value={data.collaboration || 'cross_functional_sprints'} choices={ [['cross_functional_sprints','Cross-functional sprints'],['pair_programming','Pair work'],['autonomous_modules','Own a module']] }/>
      </div>}
      {section === 'career' && <>
        <div className="check-grid">{employment.map(([id,text]) => <label className="check" key={id}><input type="checkbox" name="looking_for" value={id} defaultChecked={data.looking_for?.includes(id)}/>{text}</label>)}</div>
        <div className="form-grid">
          <Field name="preferred_roles" label="Preferred roles, separated by commas" value={data.preferred_roles?.join(', ')}/>
          <Field name="preferred_locations" label="Preferred locations" value={data.preferred_locations?.join(', ')}/>
          <Field name="min_salary_usd" label="Minimum annual compensation (USD)" type="number" min={0} max={10000000} value={data.min_salary_usd ?? undefined}/>
        </div>
      </>}
    </Form>
    {advance && ['integration','career'].includes(section) && <>
      <button className="text-button" disabled={skip.pending} onClick={() => skip.run(async () => onUpdate(await request('/users/me/onboarding/'+section+'/skip','POST')))}>Skip for now</button>
      <Notice {...skip.notice}/>
    </>}
  </div>;
}

function OnboardingForm({ initial, reload }: { initial: Profile; reload: () => Promise<Account|null> }) {
  const [profile,setProfile] = useState(initial);
  const [step,setStep] = useState(initial.step);
  const finish = useAction();
  const section = sectionNames[step-1];
  function update(next: Profile) {
    setProfile(next);
    if (next.step > profile.step || step < profile.step) setStep(Math.min(step+1,7));
  }
  if (!section) return <>
    <PageTitle title="Your profile is ready" description="Finish setup to explore projects, matching, and opportunities."/>
    <button className="button" disabled={finish.pending} onClick={() => finish.run(async () => { await request('/users/me/onboarding/complete','POST'); await reload(); go('home'); })}>Finish setup</button>
    <button className="text-button" onClick={() => setStep(6)}>Back to career preferences</button><Notice {...finish.notice}/>
  </>;
  return <>
    <div className="step-track" aria-label={`Profile setup, step ${step} of 6`}>{sectionNames.map((name,index) => <span key={name} className={index+1 <= step ? 'current' : ''}/>)}</div>
    <PageTitle title={headings[section]} description={descriptions[section]}/>
    <SectionForm key={section} section={section} profile={profile} advance onUpdate={update}/>
    {step > 1 && <button className="text-button" onClick={() => setStep(step-1)}>Back</button>}
  </>;
}

export function Onboarding({ reload }: { reload: () => Promise<Account|null> }) {
  const resource = useResource<Profile>('/users/me');
  return <div className="narrow stack"><Resource resource={resource}>{profile => <OnboardingForm initial={profile} reload={reload}/>}</Resource></div>;
}

function ProfileEditor({ initial, integration, onSaved }: { initial: Profile; integration: boolean; onSaved: () => void }) {
  const [profile,setProfile] = useState(initial);
  const [section,setSection] = useState<Section>(integration ? 'integration' : 'personal');
  const picture = profile.details.personal?.picture;
  return <>
    <PageTitle title="Profile" description="Edit what you want collaborators to know and keep your experience current."><ActionLink to="evidence" secondary>Skill evidence</ActionLink></PageTitle>
    <section className="identity">{picture && <img src={picture} alt="" width="56" height="56" referrerPolicy="no-referrer"/>}<div><h2>{profile.name}</h2><p>{profile.headline}</p></div></section>
    <div className="subnav" aria-label="Profile sections">{sectionNames.map(name => <button key={name} type="button" aria-pressed={name===section} onClick={() => setSection(name)}>{name === 'personal' ? 'About' : label(name)}</button>)}</div>
    <div className="narrow"><SectionForm key={section} section={section} profile={profile} onUpdate={next => { setProfile(next); onSaved(); }}/></div>
    <section className="section"><h2>Recent project activity</h2>
      {profile.activity.length ? profile.activity.map((item,index) => <TextRow key={index} title={item.title} subtitle={label(item.kind) + ' · ' + dates(item.created_at)}/>)
        : <Empty title="Your project record is empty">Completed tasks, evidence uploads and team submissions will appear here.</Empty>}
    </section>
  </>;
}

export function ProfilePage({ integration = false, onSaved }: { integration?: boolean; onSaved: () => void }) {
  const resource = useResource<Profile>('/users/me');
  return <Resource resource={resource}>{profile => <ProfileEditor key={String(integration)} initial={profile} integration={integration} onSaved={onSaved}/>}</Resource>;
}

export function Settings({ account, reload }: { account: Account; reload: () => Promise<Account|null> }) {
  const resource = useResource<Profile>('/users/me');
  const providers = useResource<Record<string,boolean>>('/auth/providers');
  const [deleting,setDeleting] = useState(() => /^#settings\?(confirm_delete=1|reauth=mismatch)$/.test(location.hash));
  function closeDelete() {
    setDeleting(false);
    if (location.hash.startsWith('#settings?')) go('settings');
  }
  const action = useAction();
  return <>
    <PageTitle title="Settings" description="Manage your account, sign-in methods, and recruiter visibility."/>
    <section className="section narrow"><h2>Sign-in and security</h2><p>Verified email · {account.email}</p>
      <div className="actions"><a href="#forgot" className="button secondary">{account.has_password ? 'Reset password' : 'Set a password'}</a><a href="#integration">Manage GitHub and portfolio links</a></div>
      <Resource resource={resource}>{profile => <div className="actions">
        {profile.integrations.google ? <button className="secondary" disabled={action.pending} onClick={() => action.run(async () => { await request('/users/me/integrations/google','DELETE'); resource.reload(); },'Google disconnected.')}>Disconnect Google</button>
          : providers.data?.google && <a className="button secondary" href="/api/auth/oauth/google/start?connect=true">Connect Google</a>}
      </div>}</Resource><Notice {...action.notice}/>
    </section>
    <section className="section narrow"><h2>Recruiter visibility</h2><p>Each setting is private by default. A team appears in recruiter discovery after all current members opt in and submit a project.</p>
      <Resource resource={resource}>{profile => <Form submit={async fields => { await request('/users/me/privacy','PUT', {
        share_candidate:fields.has('candidate'), share_evidence:fields.has('evidence'), share_team:fields.has('team'),
      }); resource.reload(); }} success="Privacy preferences saved.">
        <label className="check"><input type="checkbox" name="candidate" defaultChecked={profile.privacy.share_candidate}/> Let verified recruiters discover my profile</label>
        <label className="check"><input type="checkbox" name="evidence" defaultChecked={profile.privacy.share_evidence}/> Share reviewed evidence with verified recruiters when my profile is discoverable</label>
        <label className="check"><input type="checkbox" name="team" defaultChecked={profile.privacy.share_team}/> Share my team and its submissions with verified recruiters when all members agree</label>
      </Form>}</Resource>
    </section>
    {(account.roles.includes('recruiter') || account.roles.includes('organiser') || account.recruiter_status !== 'none') && <section className="section narrow">
      <h2>Organisation verification</h2><p>Status · {account.recruiter_status === 'none' ? 'Request needed' : label(account.recruiter_status)}</p>
      {account.recruiter_status !== 'approved' && account.recruiter_status !== 'pending' && <Form button="Request verification" success="Your request is awaiting review."
        submit={async fields => { await request('/recruitment/verification','POST',{organisation:str(fields,'organisation'),website:str(fields,'website'),justification:str(fields,'justification')}); await reload(); }}>
        <Field name="organisation" label="Organisation name" required max={100}/><Field name="website" label="Organisation website" type="url" required max={500}/>
        <Area name="justification" label="Describe your role and how a reviewer can confirm your affiliation" required/>
      </Form>}
    </section>}
    <section className="section"><h2>Delete account</h2><p>This permanently removes your account and profile.</p><button className="danger" onClick={() => setDeleting(true)}>Delete my account</button></section>
    {deleting && <Confirm title="Permanently delete your account" onClose={closeDelete}>
      <p>Your sessions, profile, and connections will be removed. Shared project records may be retained for teammates.</p>
      {location.hash.endsWith('reauth=mismatch') && <Notice error="Choose the provider account connected to your Cohertia profile."/>}
      {!account.has_password && account.connected_providers.filter(provider => providers.data?.[provider]).map(provider =>
        <a className="button secondary" key={provider} href={'/api/auth/oauth/'+provider+'/start?intent=delete'}>Verify with {provider === 'github' ? 'GitHub' : 'Google'}</a>)}
      {(account.has_password || account.recent_auth) ? <Form button="Permanently delete" submit={async fields => { await request('/auth/account','DELETE',{confirmation:str(fields,'confirmation'),password:String(fields.get('password') ?? '')}); await reload(); go(''); }}>
        <Field name="confirmation" label="Type DELETE to confirm" required/>
        {account.has_password && <Field name="password" label="Current password" type="password" autoComplete="current-password" required max={128}/>}
      </Form> : <p>Verify your identity to continue. You will return here for final confirmation.</p>}
    </Confirm>}
  </>;
}
