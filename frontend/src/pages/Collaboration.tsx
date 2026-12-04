import { useState } from 'react';
import { dates, go, label, request, split } from '../api';
import { Account, Challenge, Matching, Offer, Team, Workspace } from '../types';
import { ActionLink, Area, Confirm, Empty, Field, Form, Notice, PageTitle, Resource, Select, TextRow, optional, str, useAction, useResource } from '../components/UI';
import { ProjectChallenge } from './Challenges';

export const sources = [['community','Community idea'],['platform','Platform curated'],['organisation','Organisation sponsored'],['external','External hackathon'],['ai_generated','AI generated']] as const;

function Proposals({ data, reload }: { data: Matching; reload: () => void }) {
  const action = useAction();
  const proposals = data.proposals.filter(item => item.status === 'pending');
  async function decide(id: string, decision: 'accepted' | 'declined') {
    const result = await request<{status:string;team_id?:string}>('/matching/proposals/'+id+'/decision','POST',{decision});
    reload();
    if (result.status === 'formed') go('team');
  }
  return <>
    {proposals.map(proposal => <section className="section" key={proposal.id}>
      <h2>{proposal.challenge_title ? `Team proposal for ${proposal.challenge_title}` : 'Team proposal'}</h2><ul className="rationale">{proposal.rationale.map(reason => <li key={reason}>{reason}</li>)}</ul>
      {proposal.members.map((member,index) => <TextRow key={index} title={member.name} subtitle={[member.headline,label(member.role)].filter(Boolean).join(' · ')}><span className="status">{label(member.decision)}</span></TextRow>)}
      <div className="actions">
        {proposal.decision !== 'accepted' && <button className="button" disabled={action.pending} onClick={() => action.run(() => decide(proposal.id,'accepted'),'Response recorded.')}>Accept invitation</button>}
        <button className="secondary" disabled={action.pending} onClick={() => action.run(() => decide(proposal.id,'declined'),'Proposal declined.')}>Decline proposal</button>
      </div>
    </section>)}
    <Notice {...action.notice}/>
  </>;
}

export function Discover({ account }: { account: Account }) {
  const matching = useResource<Matching>('/matching');
  const [query,setQuery] = useState('');
  const [source,setSource] = useState('');
  const [form,setForm] = useState(false);
  const challenges = useResource<Challenge[]>('/hackathons?q='+encodeURIComponent(query)+'&'+(source ? 'source='+source : ''));
  const action = useAction();
  const [waiting,setWaiting] = useState('');
  const available = sources.filter(([value]) => value === 'community' || (value !== 'external' && (account.reviewer || (value==='organisation' && account.organiser_status==='approved'))));
  return <>
    <PageTitle title="Discover" description="Find collaborators and explore what you could build together."/>
    <Resource resource={matching}>{data => {
      const pending = data.proposals.some(proposal => proposal.status === 'pending');
      return <section className="section">
        <h2>Team matching</h2>
        {data.team_id ? <p>You have an active team. <a href="#team">Open My Team</a></p>
          : <><p>{data.in_pool ? `You’re available for a team of ${data.team_size}. Search whenever you’re ready to invite compatible members.` : 'Join the pool to share your name, headline, and suggested project role with people in a team proposal.'}</p>
            <div className="actions">
              {!data.in_pool ? <button className="button" disabled={action.pending} onClick={() => action.run(async () => { await request('/matching/pool','POST'); matching.reload(); },'You joined the matching pool.')}>Join matching pool</button> : <>
                <button className="button" disabled={pending || action.pending} onClick={() => action.run(async () => {
                  setWaiting(''); const result = await request<{ state:string; message?:string }>('/matching/search','POST');
                  setWaiting(result.message || ''); matching.reload();
                })}>Search and send a proposal</button>
                <button className="secondary" disabled={action.pending} onClick={() => action.run(async () => { await request('/matching/pool','DELETE'); setWaiting(''); matching.reload(); }, 'You left the matching pool.')}>Leave pool</button>
              </>}
            </div>{data.in_pool && <a href="#profile">Edit matching preferences in Profile</a>}
            {waiting && <Empty title="Waiting for compatible people">{waiting} You can return and search again as more people join.</Empty>}
          </>}
        <Notice {...action.notice}/><Proposals data={data} reload={matching.reload}/>
        {data.challenge_interests.length > 0 && <><h3>Challenge matching interests</h3>
          {data.challenge_interests.map(item => <TextRow key={item.hackathon_id} title={item.title} subtitle={`Team of ${item.desired_team_size}`}>
            <button className="secondary" disabled={action.pending} onClick={() => action.run(async () => {
              await request(`/matching/challenges/${item.hackathon_id}/interest`,'DELETE'); matching.reload();
            },'Interest removed.')}>Leave challenge matching</button></TextRow>)}</>}
      </section>;
    }}</Resource>
    <section className="section"><div className="section-heading"><h2>Project challenges</h2><button className="secondary" type="button" onClick={() => setForm(!form)}>{form ? 'Close form' : 'Add a challenge'}</button></div>
      {form && <div className="narrow"><Form button="Publish challenge" reset success="Challenge published." submit={async fields => {
        await request('/hackathons','POST',{title:str(fields,'title'),domain:str(fields,'domain'),problem_statement:str(fields,'description'),source:str(fields,'source'),external_url:optional(fields,'url'),deadline:optional(fields,'deadline'),desired_skills:split(str(fields,'skills'))});
        challenges.reload();
      }}>
        <Field name="title" label="Challenge title" max={100} required/><Field name="domain" label="Project domain" max={100} required/>
        <Select name="source" label="Source" choices={available}/><Area name="description" label="Problem statement" required max={5000}/>
        <Field name="url" label="Source or event URL" type="url" max={500}/><Field name="deadline" label="Deadline" type="date"/>
        <Field name="skills" label="Relevant skills, separated by commas"/>
      </Form></div>}
      <div className="form-grid filters">
        <label className="field"><span>Search challenges</span><input type="search" value={query} onChange={event => setQuery(event.target.value)}/></label>
        <label className="field"><span>Source</span><select value={source} onChange={event => setSource(event.target.value)}><option value="">All sources</option>{sources.map(([value,title]) => <option key={value} value={value}>{title}</option>)}</select></label>
      </div>
      <Resource resource={challenges}>{items => items.length ? items.map(item => <article className="listing" key={item.id}>
        <p className="muted">{sources.find(([id]) => id === item.source)?.[1]} · {item.domain}{item.organizer && ' · '+item.organizer}</p>
        <h3>{item.title}</h3><p className="preserve">{item.problem_statement}</p>
        {item.deadline && <p className="muted">Deadline {dates(item.deadline)}</p>}
        {item.desired_skills.length > 0 && <p className="muted">Relevant skills · {item.desired_skills.join(', ')}</p>}
        <div className="actions">{item.external_url && <a href={item.external_url} target="_blank" rel="noreferrer">View source</a>}</div>
      </article>) : <Empty title={query || source ? 'No challenges match your filters' : 'No published challenges yet'}>Share a community idea or browse <a href="#challenges">reviewed external challenges</a>.</Empty>}</Resource>
    </section>
  </>;
}

export function MyTeam() {
  const teams = useResource<Team[]>('/teams');
  const matching = useResource<Matching>('/matching');
  const offers = useResource<Offer[]>('/recruitment/offers');
  const action = useAction();
  const [leave,setLeave] = useState(false);
  const [waiting,setWaiting] = useState('');
  return <>
    <PageTitle title="My Team" description="Your collaborators, invitations, and team decisions."/>
    <Resource resource={teams}>{items => {
      const team = items.find(item => item.status==='active');
      return team ? <>
        <div className="section-heading"><div><h2>{team.name}</h2>{team.project_title && <p>{team.project_title}</p>}</div><ActionLink to="projects">Project workspace</ActionLink></div>
        <section className="section"><h2>Members</h2>{team.members.map(member => <TextRow key={member.user_id} title={member.name} subtitle={[member.headline,label(member.role_in_team)].filter(Boolean).join(' · ')}/>)}</section>
        <div className="actions">
          <button className="secondary" disabled={action.pending || team.members.length >= 6 || matching.data?.proposals.some(item => item.status==='pending')} onClick={() => action.run(async () => {
            setWaiting(''); const response = await request<{message?:string}>('/matching/search?replacement_team_id='+team.id,'POST');
            setWaiting(response.message || 'A proposal was sent for review.'); matching.reload();
          })}>Request a teammate</button>
          <button className="danger" onClick={() => setLeave(true)}>Leave team</button>
        </div>
        {waiting && <p role="status">{waiting}</p>}
        {leave && <Confirm title="Leave this team?" onClose={() => setLeave(false)}><p>You’ll lose access to this workspace. Your teammates can request a replacement.</p>
          <button className="danger" disabled={action.pending} onClick={() => action.run(async () => {
            await request('/teams/'+team.id+'/leave','POST'); setLeave(false); teams.reload(); matching.reload(); offers.reload();
          },'You left the team.')}>Leave team</button><Notice error={action.notice.error}/>
        </Confirm>}
      </> : <Empty title="You don’t have a team yet" action={<ActionLink to="discover">Explore team matching</ActionLink>}>Join the matching pool and review proposals with other members.</Empty>;
    }}</Resource>
    <Notice {...action.notice}/>
    <Resource resource={matching}>{data => <Proposals data={data} reload={() => { matching.reload(); teams.reload(); }}/>}</Resource>
    <Resource resource={offers}>{items => items.filter(item => item.decision).length > 0 && <section className="section"><h2>Recruitment offers</h2>
      {items.filter(item => item.decision).map(item => <article className="listing" key={item.id}>
        <h3>{item.title}</h3><p>{item.org_name} · {label(item.status)}</p><p className="preserve">{item.message}</p>{item.compensation && <p>{item.compensation}</p>}
        {item.status==='awaiting_member_consent' && <div className="actions">
          {item.decision!=='accepted' && <button className="button" disabled={action.pending} onClick={() => action.run(async () => { await request('/recruitment/offers/'+item.id+'/decision','POST',{decision:'accepted'}); offers.reload(); },'Response recorded.')}>Accept offer</button>}
          <button className="secondary" disabled={action.pending} onClick={() => action.run(async () => { await request('/recruitment/offers/'+item.id+'/decision','POST',{decision:'declined'}); offers.reload(); },'Offer declined.')}>Decline offer</button>
        </div>}
      </article>)}
    </section>}</Resource>
  </>;
}

const taskStates = [['todo','To do'],['in_progress','In progress'],['review','In review'],['done','Done']] as const;
const milestoneStates = [['planned','Planned'],['in_progress','In progress'],['completed','Completed']] as const;
const taskCategories = [['engineering','Engineering'],['design','Design'],['research','Research'],['documentation','Documentation'],['qa','Quality assurance'],['operations','Operations']] as const;

function WorkspacePanel({ data, reload, account }: { data: Workspace; reload: () => void; account: Account }) {
  const [tab,setTab] = useState('plan');
  const [editing,setEditing] = useState(false);
  const challenges = useResource<Challenge[]>(editing ? '/hackathons' : null);
  const action = useAction();
  const {team} = data;
  const path = '/teams/'+team.id;
  const members = team.members.map(member => [member.user_id,member.name] as const);
  async function save(route: string, method: string, payload: unknown) { await request(path+route,method,payload); reload(); }
  return <>
    <div className="section-heading"><div><h2>{team.project_title || 'Start your project'}</h2><p className="preserve muted">{team.project_summary || 'Give the team a shared goal and choose an idea or challenge.'}</p>
      {team.github_repo && <a target="_blank" rel="noreferrer" href={team.github_repo}>Open project repository</a>}
    </div><button className="secondary" onClick={() => setEditing(!editing)}>{editing ? 'Close editor' : team.project_title ? 'Edit project' : 'Set up project'}</button></div>
    <ActionLink to={`challenges?team=${team.id}`} secondary>Find challenges for this team</ActionLink>
    {team.hackathon_id && <ProjectChallenge id={team.hackathon_id}/>}
    {editing && <section className="section narrow"><Resource resource={challenges}>{items => <Form button="Save project" success="Project saved." submit={fields => save('/project','PUT',{
      name:str(fields,'name'),title:str(fields,'title'),objectives:str(fields,'objectives'),hackathon_id:optional(fields,'challenge'),repository:optional(fields,'repo'),
    })}>
      <Field name="name" label="Team name" value={team.name} required max={100}/><Field name="title" label="Project title" value={team.project_title} required max={100}/>
      <Area name="objectives" label="Project objectives" value={team.project_summary} required max={5000}/>
      <Select name="challenge" label="Challenge" value={team.hackathon_id || ''} choices={ [['','Original project idea'],...items.map(item => [item.id,item.title] as const)] }/>
      <Field name="repo" label="Project repository URL" type="url" value={team.github_repo || ''} max={500}/>
    </Form>}</Resource></section>}
    <div className="subnav" aria-label="Workspace sections">{[['plan','Plan'],['docs','Documents'],['evidence','Evidence and submissions'],['reviews','Peer reviews']].map(([id,title]) => <button key={id} aria-pressed={id===tab} onClick={() => setTab(id)}>{title}</button>)}</div>
    {tab==='plan' && <div className="split-layout">
      <section><h2>Tasks</h2>
        {data.tasks.length ? data.tasks.map(task => <article className="listing" key={task.id}>
          <h3>{task.title}</h3>{task.description && <p className="preserve">{task.description}</p>}
          <p className="muted">{members.find(([id]) => id===task.assignee_id)?.[1] || 'Unassigned'}{task.due_date && ' · Due '+dates(task.due_date)}</p>
          <Form key={task.id+task.status+task.assignee_id+task.evidence_url} button="Update task" success="Task updated." submit={fields => save('/tasks/'+task.id,'PATCH',{
            status:str(fields,'status'),assignee_id:optional(fields,'assignee'),evidence_url:optional(fields,'evidence'),
          })}>
            <Select name="status" label="Task status" choices={taskStates} value={task.status}/>
            <Select name="assignee" label="Assigned to" choices={ [['','Unassigned'],...members] } value={task.assignee_id || ''}/>
            <Field name="evidence" label="Evidence URL" type="url" value={task.evidence_url || ''} max={500}/>
          </Form>
        </article>) : <Empty title="No tasks yet">Add a task to plan what needs doing.</Empty>}
        <details className="create"><summary>Add task</summary><Form button="Add task" reset success="Task added." submit={fields => save('/tasks','POST',{
          title:str(fields,'title'),description:str(fields,'description'),assignee_id:optional(fields,'assignee'),category:str(fields,'category'),due_date:optional(fields,'due'),evidence_url:optional(fields,'evidence'),
        })}>
          <Field name="title" label="Task title" required max={100}/><Area name="description" label="Description" max={5000}/>
          <Select name="assignee" label="Assigned to" choices={ [['','Unassigned'],...members] }/><Select name="category" label="Category" choices={taskCategories}/>
          <Field name="due" label="Due date" type="date"/><Field name="evidence" label="Evidence URL" type="url" max={500}/>
        </Form></details>
      </section>
      <section><h2>Milestones</h2>
        {data.milestones.length ? data.milestones.map(item => <article className="listing" key={item.id}><h3>{item.title}</h3><p>{item.description}</p><p className="muted">Target {dates(item.target_date)}</p>
          <label className="field"><span>Status</span><select value={item.status} disabled={action.pending} onChange={event => {
            const status = event.target.value; void action.run(() => save('/milestones/'+item.id,'PATCH',{status}),'Milestone updated.');
          }}>{milestoneStates.map(([id,title]) => <option key={id} value={id}>{title}</option>)}</select></label></article>)
          : <Empty title="No milestones scheduled">Choose a target date for an important deliverable.</Empty>}
        <details className="create"><summary>Add milestone</summary><Form button="Add milestone" reset success="Milestone added." submit={fields => save('/milestones','POST',{title:str(fields,'title'),description:str(fields,'description'),target_date:str(fields,'date')})}>
          <Field name="title" label="Milestone title" required max={100}/><Area name="description" label="Description" max={5000}/><Field name="date" label="Target date" type="date" required/>
        </Form></details>
      </section>
    </div>}
    {tab==='docs' && <section className="narrow stack"><h2>Documents</h2>
      {data.docs.length ? data.docs.map(item => <details key={item.id}><summary>{item.title}</summary><p className="preserve">{item.content}</p></details>) : <Empty title="No shared documents">Use this space for notes, research or decisions the team wants to keep.</Empty>}
      <Form button="Add document" reset success="Document added." submit={fields => save('/docs','POST',{title:str(fields,'title'),content:str(fields,'content')})}>
        <Field name="title" label="Document title" required max={100}/><Area name="content" label="Document content" required max={5000}/>
      </Form></section>}
    {tab==='evidence' && <div className="split-layout">
      <section className="stack"><h2>Evidence files</h2>{data.uploads.length ? data.uploads.map(file => <TextRow key={file.id} title={<a href={'/api'+path+'/uploads/'+file.id}>{file.filename}</a>} subtitle={dates(file.created_at)}/>) : <Empty title="No evidence files yet">Upload work that helps the team document its contributions.</Empty>}
        <Form button="Upload evidence" reset success="File uploaded." submit={async fields => {
          const file = fields.get('file');
          if (!(file instanceof File) || !file.size || file.size>5*1024*1024) throw new Error('Choose a non-empty file of 5 MB or less.');
          await save('/uploads?filename='+encodeURIComponent(file.name),'POST',file);
        }}><label className="field"><span>Evidence file (up to 5 MB)</span><input type="file" name="file" required/></label></Form>
      </section>
      <section className="stack"><h2>Project submissions</h2>{data.submissions.length ? data.submissions.map(item => <article className="listing" key={item.id}><h3>{item.title}</h3><p className="preserve">{item.summary}</p><p className="muted">Submitted {dates(item.submitted_at)}</p>
        <div className="actions"><a href={item.repo_url} target="_blank" rel="noreferrer">Repository</a>{item.demo_url && <a href={item.demo_url} target="_blank" rel="noreferrer">Project demo</a>}</div></article>)
        : <Empty title="No projects submitted">When your project is ready, record a submission here.</Empty>}
        <Form button="Submit project" reset success="Project submitted. The activity is recorded on team members’ profiles." submit={fields => save('/submissions','POST',{
          title:str(fields,'title'),summary:str(fields,'summary'),repo_url:str(fields,'repository'),demo_url:optional(fields,'demo'),
        })}>
          <Field name="title" label="Submission title" required max={100}/><Area name="summary" label="What did your team build?" required max={5000}/>
          <Field name="repository" label="Submission repository URL" type="url" max={500} required/><Field name="demo" label="Demo URL" type="url" max={500}/>
        </Form>
      </section>
    </div>}
    {tab==='reviews' && <section className="narrow stack"><h2>Peer reviews</h2>
      {data.peer_reviews.length ? data.peer_reviews.map(item => <TextRow key={item.id} title={item.evaluatee_id===account.id ? 'Review received' : 'Review for '+item.evaluatee_name}
          subtitle={<>{dates(item.created_at)}<p className="preserve">{item.feedback}</p><p>Technical {item.technical_rating}/5 · Collaboration {item.collaboration_rating}/5 · Non-coding {item.non_coding_rating}/5 · Communication {item.communication_rating}/5</p></>}/>) : <Empty title="No peer reviews yet">Reviews you write or receive appear here.</Empty>}
      {data.submissions.length>0 && members.some(([id]) => id!==account.id && !data.peer_reviews.some(review => review.evaluator_id===account.id && review.evaluatee_id===id)) ? <Form button="Send peer review" reset success="Peer review sent." submit={fields => save('/peer-evaluations','POST',{
        evaluatee_id:str(fields,'teammate'),technical_rating:Number(str(fields,'technical')),collaboration_rating:Number(str(fields,'collaboration')),
        non_coding_rating:Number(str(fields,'non-coding')),communication_rating:Number(str(fields,'communication')),feedback:str(fields,'feedback'),
      })}>
        <Select name="teammate" label="Teammate" choices={members.filter(([id]) => id!==account.id && !data.peer_reviews.some(review => review.evaluator_id===account.id && review.evaluatee_id===id))}/>
        <div className="form-grid">{[['technical','Technical contribution'],['collaboration','Collaboration'],['non-coding','Non-coding contribution'],['communication','Communication']].map(([id,title]) => <Field key={id} name={id} label={title+' (1–5)'} type="number" min={1} max={5} required/>)}</div>
        <Area name="feedback" label="Describe specific contributions and feedback" required max={5000}/>
      </Form> : <p className="muted">You can review each teammate once after a project submission.</p>}
    </section>}
    <Notice {...action.notice}/>
  </>;
}

export function Projects({ account }: { account: Account }) {
  const teams = useResource<Team[]>('/teams');
  const team = teams.data?.find(item => item.status === 'active');
  const workspace = useResource<Workspace>(team ? '/teams/'+team.id+'/workspace' : null);
  return <><PageTitle title="Projects" description="Plan work, track progress, and record what your team builds."/>
    <Resource resource={teams}>{() => team ? <Resource resource={workspace}>{data => <WorkspacePanel key={team.id} data={data} reload={workspace.reload} account={account}/>}</Resource>
      : <Empty title="Your project workspace will appear here" action={<ActionLink to="discover">Find teammates</ActionLink>}>A team workspace opens once all proposed teammates accept.</Empty>}</Resource></>;
}

export function Messages() {
  const teams = useResource<Team[]>('/teams');
  const team = teams.data?.find(item => item.status === 'active');
  const workspace = useResource<Workspace>(team ? '/teams/'+team.id+'/workspace' : null);
  return <><PageTitle title="Messages" description="Keep your team conversation together."/>
    <Resource resource={teams}>{() => team ? <Resource resource={workspace}>{data => <section className="narrow stack"><div className="section-heading"><h2>{team.name}</h2><button className="secondary" onClick={workspace.reload}>Refresh messages</button></div>
      {data.messages.length ? <div className="message-list" aria-live="polite">{data.messages.map(message => <article className="message" key={message.id}>
        <header><strong>{message.sender_name}</strong><time dateTime={message.created_at}>{new Date(message.created_at).toLocaleString()}</time></header><p className="preserve">{message.content}</p>
      </article>)}</div> : <Empty title="Start the conversation">Send the first message to your teammates.</Empty>}
      <Form button="Send message" reset success="Message sent." submit={async fields => { await request('/teams/'+team.id+'/messages','POST',{content:str(fields,'message')}); workspace.reload(); }}>
        <Area name="message" label="Message to your team" required max={5000}/>
      </Form>
    </section>}</Resource> : <Empty title="No team conversations" action={<ActionLink to="discover">Explore matching</ActionLink>}>You’ll be able to message teammates once a team forms.</Empty>}</Resource>
  </>;
}
