import { useState } from 'react';
import { Account, Category, WorkspaceMode } from '../types';
import { dates, go, label, request, split } from '../api';
import { ActionLink, Area, Empty, Field, Form, PageTitle, Resource, Select, TextRow, str, useResource } from '../components/UI';
import { Onboarding } from './Profile';

type ProfessionalRole = Exclude<Category, 'builder'>;
type Reload = () => Promise<Account | null>;

export const workspaceLabels: Record<WorkspaceMode, string> = {
  builder: 'Builder', recruiter: 'Recruiter', organiser: 'Organiser', reviewer: 'Reviewer',
};

const purposes: Record<Category, string> = {
  builder: 'Find challenges and teammates, and build a portfolio of your work.',
  recruiter: 'Find consenting individuals and teams with demonstrated skills.',
  organiser: 'Publish events and challenges on behalf of your organisation.',
};

export function RoleApplication({ role, account, reload }: { role: ProfessionalRole; account: Account; reload: Reload }) {
  const recruiter = role === 'recruiter';
  return <div className="narrow stack">
    <PageTitle title={workspaceLabels[role] + ' setup'} description="A reviewer will check your organisation affiliation before granting access."/>
    <Form button="Submit for verification" submit={async fields => {
      const shared = {organisation:str(fields,'organisation'), name:str(fields,'name'), designation:str(fields,'designation'),
        official_email:str(fields,'official_email'), website:str(fields,'website'), evidence:str(fields,'evidence')};
      const details = recruiter ? {affiliation:str(fields,'affiliation'), hiring_preferences:split(str(fields,'hiring_preferences'))}
        : {description:str(fields,'description'), experience:str(fields,'experience')};
      await request(`/workspaces/${role}/application`, 'POST', {...shared, ...details});
      await reload(); go('home');
    }}>
      <Field name="name" label="Professional name" value={account.name} autoComplete="name" required max={100}/>
      <Field name="designation" label="Designation" autoComplete="organization-title" required max={100}/>
      <Field name="organisation" label="Organisation name" autoComplete="organization" required max={100}/>
      <Field name="official_email" label="Official organisation email" type="email" required max={254}/>
      <Field name="website" label="Official website" type="url" required max={500}/>
      {recruiter ? <><Area name="affiliation" label="How are you affiliated with the organisation?" required max={300}/>
        <Field name="hiring_preferences" label="Hiring priorities, separated by commas" max={500}/></>
        : <><Area name="description" label="Organisation description" required max={2000}/>
          <Area name="experience" label="Previous hackathon experience" max={2000}/></>}
      <Area name="evidence" label="Verification evidence, such as a public staff directory or event page" required max={2000}/>
    </Form>
  </div>;
}

export function ChooseRole({ account, reload }: { account: Account; reload: Reload }) {
  const [category, setCategory] = useState<Category | null>(account.onboarding_step > 1 ? 'builder' : null);
  if (category) return <><button className="text-button" onClick={() => setCategory(null)}>Choose a different account category</button>
    {category === 'builder' ? <Onboarding reload={reload}/> : <RoleApplication role={category} account={account} reload={reload}/>}</>;
  return <div className="narrow stack"><PageTitle title="How will you use Cohertia?"/>
    {(Object.keys(purposes) as Category[]).map(role => <section className="listing" key={role}>
      <h2>{workspaceLabels[role]}</h2><p>{purposes[role]}</p>
      <button className="secondary" onClick={() => setCategory(role)}>Continue as {workspaceLabels[role].toLowerCase()}</button>
    </section>)}
  </div>;
}

export function RoleAccess({ account }: { account: Account }) {
  return <section className="section narrow"><h2>Workspace access</h2>
    {!account.builder_ready && <TextRow title="Builder" subtitle="Set up a builder profile to find teammates and work on projects."><ActionLink to="setup-builder" secondary>Set up</ActionLink></TextRow>}
    {(['recruiter','organiser'] as const).map(role => {
      const status = account[`${role}_status`];
      return <TextRow key={role} title={workspaceLabels[role]} subtitle={status === 'none' ? purposes[role] : label(status)}>
        {(status === 'none' || status === 'declined') && <ActionLink to={`setup-${role}`} secondary>{status === 'declined' ? 'Apply again' : 'Apply'}</ActionLink>}
      </TextRow>;
    })}
  </section>;
}

export function PendingWorkspace({ account, reload }: { account: Account; reload: Reload }) {
  return <><PageTitle title={`${workspaceLabels[account.account_category]} workspace`}/>
    <p>{account[account.account_category === 'organiser' ? 'organiser_status' : 'recruiter_status'] === 'pending'
      ? 'Your affiliation is awaiting review.' : 'Your affiliation request was declined. You can submit updated evidence.'}</p>
    <RoleAccess account={account}/><Form button="Refresh approval status" submit={async () => { await reload(); }}>{null}</Form>
  </>;
}

export function RecruiterOverview() {
  const listings = useResource<{id:string; title:string; status:string; created_at:string}[]>('/recruitment/my-opportunities');
  return <><PageTitle title="Recruiter overview" description="Manage your organisation’s listings and reach builders who have chosen to share their work.">
    <ActionLink to="recruiting">Discover talent</ActionLink></PageTitle>
    <section className="section"><div className="section-heading"><h2>Your listings</h2><ActionLink to="opportunities" secondary>Manage listings</ActionLink></div>
      <Resource resource={listings}>{items => items.length ? items.slice(0,5).map(item => <TextRow key={item.id} title={item.title} subtitle={`${label(item.status)} · ${dates(item.created_at)}`}/>)
        : <Empty title="You haven’t published a listing">Create a listing to share a role or team opportunity.</Empty>}</Resource>
    </section></>;
}

export function OrganiserOverview() {
  const resource = useResource<{affiliation:{organisation:string; website:string} | null; events:{id:string; title:string; status:string; deadline:string}[]}>('/workspaces/organiser/overview');
  return <><PageTitle title="Organiser overview" description="Review the events published from your verified account."><ActionLink to="publish-event">Publish a challenge</ActionLink></PageTitle>
    <Resource resource={resource}>{data => <section className="section"><h2>{data.affiliation?.organisation || 'My hackathons'}</h2>
      {data.events.length ? data.events.map(event => <TextRow key={event.id} title={event.title} subtitle={label(event.status) + (event.deadline ? ' · ' + dates(event.deadline) : '')}/>)
        : <Empty title="You haven’t published a challenge"/>}
    </section>}</Resource></>;
}

export function PublishEvent() {
  return <div className="narrow"><PageTitle title="Publish an organisation challenge"/>
    <Form button="Publish challenge" submit={async fields => {
      await request('/hackathons','POST',{title:str(fields,'title'), domain:str(fields,'domain'), source:'organisation',
        problem_statement:str(fields,'problem_statement'), deadline:str(fields,'deadline') || null,
        desired_skills:split(str(fields,'skills'))});
      go('home');
    }}>
      <Field name="title" label="Title" required max={100}/><Field name="domain" label="Domain" required max={100}/>
      <Area name="problem_statement" label="Problem statement" required max={5000}/>
      <Field name="deadline" label="Deadline" type="date"/><Field name="skills" label="Skills, separated by commas"/>
    </Form></div>;
}

interface OrganiserRequest {
  user_id:string; organisation:string; website:string; official_email:string; representative_name:string;
  representative_role:string; description:string; previous_experience:string; verification_evidence:string;
}

export function OrganiserReview() {
  const resource = useResource<OrganiserRequest[]>('/workspaces/organiser/verification');
  return <section className="section"><h2>Organiser verification</h2>
    <Resource resource={resource}>{items => items.length ? items.map(item => <article className="listing narrow" key={item.user_id}>
      <h3>{item.organisation}</h3><p>{item.representative_name} · {item.representative_role} · {item.official_email}</p>
      <p>{item.description}</p>{item.previous_experience && <p>{item.previous_experience}</p>}
      <p className="preserve">{item.verification_evidence}</p><a href={item.website} target="_blank" rel="noreferrer">Organisation website</a>
      <Form button="Record decision" submit={async fields => {
        await request('/workspaces/organiser/verification/'+item.user_id,'POST',{decision:str(fields,'decision'), notes:str(fields,'notes')}); resource.reload();
      }}><Select name="decision" label="Decision" choices={ [['approved','Approve'],['declined','Decline']] }/>
        <Area name="notes" label="Verification rationale" required max={2000}/></Form>
    </article>) : <Empty title="No pending organiser requests"/>}</Resource>
  </section>;
}
