import { dates, go, label, request, split } from '../api';
import { Matching } from '../types';
import { ActionLink, Area, Empty, Field, Form, PageTitle, Resource, Select, TextRow, str, useResource } from '../components/UI';

const formats = [['online','Online'],['in_person','In person'],['hybrid','Hybrid']] as const;

export function PartnershipPage() {
  return <main className="onboarding-main"><div className="narrow stack"><ActionLink to="" secondary>Home</ActionLink>
    <PageTitle title="Partner with Cohertia" description="Tell us about your event and the support your organisation needs for team formation, submissions, or judging."/>
    <Form button="Request a partnership" reset success="Your request was submitted for review." submit={async fields => {
      await request('/events/partnerships','POST',Object.fromEntries(['organisation_name','website','contact_name','contact_email','event_scale','goals'].map(key => [key,str(fields,key)])));
    }}><Field name="organisation_name" label="Organisation" required max={100}/><Field name="website" label="Official website" type="url" required/>
      <Field name="contact_name" label="Contact name" required max={100}/><Field name="contact_email" label="Work email" type="email" required/>
      <Field name="event_scale" label="Expected event size" max={160}/><Area name="goals" label="What would you like to do together?" required max={3000}/>
    </Form></div></main>;
}

export function PartnershipReview() {
  const resource = useResource<{id:string; organisation_name:string; website:string; contact_name:string; contact_email:string; event_scale:string; goals:string}[]>('/events/partnerships/review');
  return <><PageTitle title="Partnership requests"/>
    <Resource resource={resource}>{items => items.length ? items.map(item => <article className="listing narrow" key={item.id}>
      <h2>{item.organisation_name}</h2><p>{item.contact_name} · {item.contact_email}</p><a href={item.website} rel="noreferrer" target="_blank">Official website</a>
      {item.event_scale && <p>{item.event_scale}</p>}<p>{item.goals}</p>
      <Form button="Record decision" submit={async fields => {
        await request(`/events/partnerships/${item.id}/review`,'POST',{decision:str(fields,'decision'),notes:str(fields,'notes')}); resource.reload();
      }}><Select name="decision" label="Decision" choices={ [['approved','Approve'],['declined','Decline']] }/>
        <Area name="notes" label="Review rationale" required max={2000}/></Form>
    </article>) : <Empty title="No pending partnership requests"/>}</Resource></>;
}

export function PublishNativeEvent() {
  return <div className="narrow"><PageTitle title="Create an event"/>
    <Form button="Publish event" submit={async fields => {
      const result = await request<{id:string}>('/events','POST',{title:str(fields,'title'),domain:str(fields,'domain'),summary:str(fields,'summary'),
        eligibility:str(fields,'eligibility'),format:str(fields,'format'),team_min:Number(str(fields,'team_min')),team_max:Number(str(fields,'team_max')),
        registration_deadline:new Date(str(fields,'registration_deadline')).toISOString(),submission_deadline:new Date(str(fields,'submission_deadline')).toISOString()});
      go(`manage-event/${result.id}`);
    }}><Field name="title" label="Event title" required max={100}/><Field name="domain" label="Domain" required max={100}/>
      <Area name="summary" label="Event summary" required max={5000}/><Area name="eligibility" label="Eligibility" required max={2000}/>
      <Select name="format" label="Format" choices={formats}/>
      <div className="form-grid"><Field name="team_min" label="Minimum team size" type="number" min={1} max={6} value={1} required/>
        <Field name="team_max" label="Maximum team size" type="number" min={1} max={6} value={4} required/>
        <Field name="registration_deadline" label="Registration deadline, local time" type="datetime-local" required/>
        <Field name="submission_deadline" label="Submission deadline, local time" type="datetime-local" required/></div>
    </Form></div>;
}

interface Submission { id:string; title:string; summary:string; team:string; repo_url:string; demo_url:string|null }
interface EventData {
  title:string; summary:string; organiser:string; format:string|null; eligibility:string|null; registration_deadline:string|null;
  submission_deadline:string|null; team_min:number; team_max:number; registered:boolean; achievements:string[];
  statements:{id:string; title:string; summary:string; skills:string[]}[];
  announcements:{title:string; body:string; created_at:string}[];
}
interface EventManagement {
  title:string; registrations:{id:string; status:string; achievement:string|null; name:string; kind:string; statement:string|null}[];
  judges:{name:string}[]; submissions:Submission[];
  evaluations:{submission_id:string; innovation_score:number; execution_score:number; impact_score:number; comments:string; name:string}[];
}

export function NativeEvent({ id }: { id: string }) {
  const resource = useResource<EventData>('/events/'+id);
  const matching = useResource<Matching>('/matching');
  const teamId = matching.data?.team_id;
  return <Resource resource={resource}>{event => <>
    <PageTitle title={event.title} description={event.organiser}/><p className="preserve">{event.summary}</p>
    <p>{event.format && `${label(event.format)} · `}Teams of {event.team_min}–{event.team_max}</p>
    {event.eligibility && <p><strong>Eligibility</strong> · {event.eligibility}</p>}
    {event.registration_deadline && <p>Registration deadline · {new Date(event.registration_deadline).toLocaleString()}</p>}
    {event.submission_deadline && <p>Submission deadline · {new Date(event.submission_deadline).toLocaleString()}</p>}
    {event.statements.length > 0 && <section className="section"><h2>Problem statements</h2>{event.statements.map(item => <article className="listing" key={item.id}>
      <h3>{item.title}</h3><p>{item.summary}</p>{item.skills.length > 0 && <p>Skills · {item.skills.join(', ')}</p>}
    </article>)}</section>}
    {event.registered && <p role="status">Registered for this event.</p>}
    {event.achievements.map((item,index) => <TextRow key={index} title={item} subtitle="Organiser-recorded achievement"/>)}
    {!event.registered && event.registration_deadline && Date.parse(event.registration_deadline) > Date.now() && <div className="narrow"><Form button="Register" submit={async fields => {
      await request(`/events/${id}/registrations`,'POST',{team_id:fields.has('team') ? teamId : null, statement_id:str(fields,'statement_id') || null}); resource.reload();
    }}><Select name="statement_id" label="Problem statement" choices={ [['','Choose later'],...event.statements.map(item => [item.id,item.title] as const)] }/>
      {teamId && <label className="check"><input type="checkbox" name="team"/> Register my active team with its agreement</label>}
    </Form></div>}
    {event.announcements.length > 0 && <section className="section"><h2>Announcements</h2>{event.announcements.map((item,index) => <article className="listing" key={index}>
      <h3>{item.title}</h3><p>{item.body}</p><small>{dates(item.created_at)}</small>
    </article>)}</section>}
  </>}</Resource>;
}

function SubmissionLinks({ item }: { item: Submission }) {
  return <><h3>{item.title}</h3><p>{item.team} · {item.summary}</p>
    <div className="actions"><a href={item.repo_url} target="_blank" rel="noreferrer">Project repository</a>
      {item.demo_url && <a href={item.demo_url} target="_blank" rel="noreferrer">Demonstration</a>}</div></>;
}

export function ManageEvent({ id }: { id: string }) {
  const resource = useResource<EventManagement>(`/events/${id}/manage`);
  async function create(route: string, data: unknown) { await request(`/events/${id}/${route}`,'POST',data); resource.reload(); }
  return <Resource resource={resource}>{event => <><PageTitle title={event.title}><ActionLink to={`event/${id}`} secondary>View event</ActionLink></PageTitle>
    <section className="section"><h2>Registrations</h2>
      {event.registrations.length ? event.registrations.map(item => <article className="listing narrow" key={item.id}>
        <TextRow title={item.name} subtitle={`${label(item.kind)} · ${label(item.status)}${item.statement ? ' · '+item.statement : ''}`}/>
        <details><summary>Record participation or achievement</summary><Form button="Record completion" submit={async fields => {
          await request(`/events/${id}/registrations/${item.id}/completion`,'PUT',{achievement:str(fields,'achievement')}); resource.reload();
        }}><Field name="achievement" label="Achievement" value={item.achievement || ''} max={160}/></Form></details>
      </article>) : <Empty title="No registrations yet"/>}
    </section>
    <section className="section"><h2>Project submissions</h2>{event.submissions.length ? event.submissions.map(item => <article className="listing" key={item.id}>
      <SubmissionLinks item={item}/>{event.evaluations.filter(score => score.submission_id === item.id).map((score,index) => <TextRow key={index} title={score.name}
        subtitle={`Innovation ${score.innovation_score}/10 · Execution ${score.execution_score}/10 · Impact ${score.impact_score}/10 · ${score.comments}`}/>)}
    </article>) : <Empty title="No submissions from registered teams"/>}</section>
    <section className="section narrow"><h2>Judges</h2>{event.judges.map((judge,index) => <TextRow key={index} title={judge.name}/>)}
      <Form button="Assign judge" reset success="Judge assigned." submit={fields => create('judges',{email:str(fields,'email')})}>
        <Field name="email" label="Verified Cohertia account email" type="email" required/>
      </Form>
    </section>
    <section className="section narrow"><h2>Problem statements</h2>
      <Form button="Add problem statement" reset success="Problem statement published." submit={fields => create('statements',{title:str(fields,'title'),summary:str(fields,'summary'),skills:split(str(fields,'skills'))})}>
        <Field name="title" label="Title" max={100} required/><Area name="summary" label="Statement" max={5000} required/><Field name="skills" label="Skills, separated by commas"/>
      </Form>
    </section>
    <section className="section narrow"><h2>Announcements</h2>
      <Form button="Publish announcement" reset success="Announcement published." submit={fields => create('announcements',{title:str(fields,'title'),body:str(fields,'body')})}>
        <Field name="title" label="Title" max={100} required/><Area name="body" label="Announcement or event results" max={5000} required/>
      </Form>
    </section>
  </>}</Resource>;
}

export function Judging({ id }: { id?: string }) {
  const assignments = useResource<{id:string;title:string}[]>(id ? null : '/events/judging');
  const queue = useResource<{title:string;submissions:Submission[]}>(id ? `/events/${id}/judging` : null);
  if (!id) return <><PageTitle title="Judging assignments"/><Resource resource={assignments}>{events => events.length ? events.map(event =>
    <TextRow key={event.id} title={event.title}><ActionLink to={`judging/${event.id}`} secondary>Review submissions</ActionLink></TextRow>) : <Empty title="No judging assignments"/>}</Resource></>;
  return <Resource resource={queue}>{event => <><PageTitle title={`Judging · ${event.title}`}/>{event.submissions.length ? event.submissions.map(item => <article className="listing narrow" key={item.id}>
    <SubmissionLinks item={item}/><Form button="Record evaluation" success="Evaluation saved." submit={async fields => {
      await request(`/events/${id}/judging/${item.id}`,'PUT',{innovation_score:Number(str(fields,'innovation_score')),execution_score:Number(str(fields,'execution_score')),
        impact_score:Number(str(fields,'impact_score')),comments:str(fields,'comments')});
    }}><div className="form-grid"><Field name="innovation_score" label="Innovation (1–10)" type="number" min={1} max={10} required/>
      <Field name="execution_score" label="Execution (1–10)" type="number" min={1} max={10} required/>
      <Field name="impact_score" label="Impact (1–10)" type="number" min={1} max={10} required/></div>
      <Area name="comments" label="Evaluation rationale" max={3000} required/>
    </Form></article>) : <Empty title="No submissions ready for review"/>}</>}</Resource>;
}
