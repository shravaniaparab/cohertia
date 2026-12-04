import { useState } from 'react';
import { dates, label, request, split } from '../api';
import { Dispute, Evidence, Offer, Opportunity } from '../types';
import { ActionLink, Area, Confirm, Empty, Field, Form, Notice, PageTitle, Resource, Select, TextRow, optional, str, useAction, useResource } from '../components/UI';
import { employment } from './Profile';
import { ListingMatches, MatchExplanation, OfferCandidate } from './RecruitmentPipeline';

const opportunityTypes = [...employment,['team_contract','Team contract']] as const;
const evidenceSources = [['artifact','Work artifact'],['github','GitHub repository or contribution'],['assessment','Technical assessment'],['project','Completed project'],['peer_review','Peer review']] as const;
const evidenceStates: Record<string,string> = { submitted:'Submitted for review', supported:'Evidence-supported', assessment_verified:'Assessment-verified', project_demonstrated:'Demonstrated through a project', withdrawn:'Withdrawn' };

function OpportunityList({ recruiter = false }: { recruiter?: boolean }) {
  const [query,setQuery] = useState('');
  const [type,setType] = useState('');
  const opportunities = useResource<Opportunity[]>(`/recruitment/opportunities?q=${encodeURIComponent(query)}&kind=${type}`);
  const [publishing,setPublishing] = useState(false);
  const own = useResource<{id:string;title:string;status:string;created_at:string}[]>(recruiter ? '/recruitment/my-opportunities' : null);
  const [closing,setClosing] = useState<{id:string;title:string}|null>(null);
  const action = useAction();
  return <>
    {recruiter && <div className="actions"><button className="secondary" onClick={() => setPublishing(!publishing)}>{publishing ? 'Close form' : 'Publish an opportunity'}</button></div>}
    {publishing && <section className="section narrow"><h2>New opportunity</h2><Form button="Publish opportunity" reset success="Opportunity published." submit={async fields => {
      const number = (key: string) => str(fields,key) ? Number(str(fields,key)) : null;
      await request('/recruitment/opportunities','POST',{
        title:str(fields,'title'),type:str(fields,'type'),target:str(fields,'target'),location:str(fields,'location'),
        remote_policy:str(fields,'policy'),international:fields.has('international'),salary_min:number('min'),salary_max:number('max'),
        currency:str(fields,'currency').toUpperCase(),skills:split(str(fields,'skills')),domain:str(fields,'domain'),
        description:str(fields,'description'),eligibility:str(fields,'eligibility'),application_url:str(fields,'url'),
      }); opportunities.reload(); own.reload();
    }}>
      <div className="form-grid">
        <Field name="title" label="Job title" required max={100}/><Select name="type" label="Opportunity type" choices={opportunityTypes}/>
        <Field name="domain" label="Field or industry" required max={100}/><Field name="location" label="Location" required max={100}/>
        <Select name="target" label="Applicants" choices={ [['individual','Individuals'],['team','Teams'],['both','Individuals and teams']] }/>
        <Select name="policy" label="Remote policy" choices={ [['remote','Remote'],['hybrid','Hybrid'],['onsite','On-site']] }/>
        <Field name="min" label="Minimum annual compensation (optional)" type="number" min={0} max={10000000}/>
        <Field name="max" label="Maximum annual compensation (optional)" type="number" min={0} max={10000000}/>
        <Field name="currency" label="Currency code" value="USD" required max={3}/><Field name="skills" label="Required skills, separated by commas"/>
      </div>
      <label className="check"><input type="checkbox" name="international"/> Accept international applicants</label>
      <Area name="description" label="Description" required max={5000}/><Area name="eligibility" label="Eligibility requirements" required/>
      <Field name="url" label="Application link" type="url" required max={500}/>
    </Form></section>}
    {recruiter && <section className="section"><h2>Your listings</h2><Resource resource={own}>{items => items.length
      ? items.map(item => <TextRow key={item.id} title={item.title} subtitle={label(item.status)+' · '+dates(item.created_at)}>
        {item.status==='open' && <button className="secondary" onClick={() => setClosing(item)}>Close listing</button>}
      </TextRow>) : <Empty title="You haven’t published a listing yet"/>}</Resource><Notice message={action.notice.message}/></section>}
    {closing && <Confirm title="Close this listing?" onClose={() => setClosing(null)}><p>{closing.title} will disappear from the public listings.</p>
      <button className="danger" disabled={action.pending} onClick={() => action.run(async () => {
        await request('/recruitment/opportunities/'+closing.id+'/close','POST'); own.reload(); opportunities.reload(); setClosing(null);
      },'Listing closed.')}>Close listing</button><Notice error={action.notice.error}/>
    </Confirm>}
    <div className="form-grid filters"><label className="field"><span>Search opportunities</span><input type="search" value={query} onChange={event => setQuery(event.target.value)}/></label>
      <label className="field"><span>Opportunity type</span><select value={type} onChange={event => setType(event.target.value)}><option value="">All opportunities</option>{opportunityTypes.map(([id,title]) => <option key={id} value={id}>{title}</option>)}</select></label>
    </div>
    <Resource resource={opportunities}>{items => items.length ? items.map(item => <article className="listing" key={item.id}>
      <p className="muted">{item.org_name} · {opportunityTypes.find(([id]) => id===item.opportunity_type)?.[1]} · {item.location} ({label(item.remote_policy)})</p>
      <h2>{item.title}</h2><p className="preserve">{item.description}</p>
      <p><strong>Eligibility</strong> · {item.eligibility}{item.international && ' · International candidates welcome'}</p>
      {item.skills.length > 0 && <p>Required skills · {item.skills.join(', ')}</p>}
      {item.salary_min !== null && item.salary_max !== null && <p>Annual compensation · {item.currency} {item.salary_min.toLocaleString()}–{item.salary_max.toLocaleString()}</p>}
      {item.reasons.length > 0 && <ul className="rationale">{item.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>}
      <p className="muted">{item.source} · Published {dates(item.created_at)}</p><a className="button secondary" href={item.application_url} target="_blank" rel="noreferrer">View application</a>
    </article>) : <Empty title={query || type ? 'No opportunities match your filters' : 'No published opportunities yet'}>Listings from verified organisations will appear here when available.</Empty>}</Resource>
  </>;
}

export function Opportunities({ manage = false }: { manage?: boolean }) {
  return <><PageTitle title={manage ? 'Manage listings' : 'Job opportunities'} description={manage ? 'Publish and close listings for your organisation.' : 'Explore genuine listings and see where they overlap with your profile.'}/><OpportunityList recruiter={manage}/></>;
}

export function EvidencePage() {
  const resource = useResource<{items:Evidence[];disputes:Dispute[]}>('/verification/evidence');
  const sources = useResource<Record<string,{id:string;title:string;created_at:string}[]>>('/verification/sources');
  const [source,setSource] = useState('artifact');
  const sourceRecords = sources.data?.[source] ?? [];
  const [disputing,setDisputing] = useState<Evidence|null>(null);
  const [withdrawing,setWithdrawing] = useState<Evidence|null>(null);
  const action = useAction();
  return <>
    <PageTitle title="Skill evidence" description="Document where you’ve used a skill and review what the evidence supports."/>
    <section className="section narrow"><p>Skills listed on your profile are self-reported. A connected account confirms ownership. Evidence can receive a separate review for a work artifact, completed project, or assessment.</p>
      <Form button="Submit evidence for review" reset success="Evidence submitted for review." submit={async fields => {
        await request('/verification/evidence','POST',{skill_name:str(fields,'skill'),source,title:str(fields,'title'),reference:optional(fields,'url'),record_id:optional(fields,'record'),limitations:str(fields,'limitations')}); resource.reload(); setSource('artifact');
      }}>
        <div className="form-grid"><Field name="skill" label="Skill demonstrated" required max={100}/><label className="field"><span>Evidence source</span><select value={source} onChange={event => setSource(event.target.value)}>
          {evidenceSources.map(([id,text]) => <option key={id} value={id}>{text}</option>)}</select></label></div>
        {sourceRecords.length > 0 && <><Select key={source} name="record" label="Cohertia record" choices={ [['','Use an external link'],...sourceRecords.map(item => [item.id,item.title+' · '+dates(item.created_at)] as const)] }/>
          <p className="muted">Selecting a record shares the recorded submission title or peer feedback with reviewers.</p></>}
        <Field name="title" label="Evidence title" required max={100}/><Field name="url" label="Supporting link" type="url" required={!sourceRecords.length} max={500}/>
        <Area name="limitations" label="What did you contribute, and what can this evidence establish?" required max={1200}/>
      </Form>
    </section>
    <section className="section"><h2>Your evidence</h2><Resource resource={resource}>{data => data.items.length ? data.items.map(item => <article className="listing" key={item.id}>
      <p className="muted">{item.skill_name} · {evidenceSources.find(([id]) => id===item.source)?.[1]} · {dates(item.created_at)}</p>
      <h3>{item.title}</h3><p><strong>{evidenceStates[item.status]}</strong>{item.reviewed_at && ' · Reviewed '+dates(item.reviewed_at)}</p>
      <p className="preserve">{item.limitations}</p>
      {item.record_summary && item.record_date && <p className="preserve">Cohertia record · {dates(item.record_date)} · {item.record_summary}</p>}
      {item.reference && <a href={item.reference} target="_blank" rel="noreferrer">Open evidence</a>}
      {item.review_notes && <p className="preserve">Reviewer notes · {item.review_notes}</p>}
      {data.disputes.filter(dispute => dispute.evidence_id===item.id).map(dispute => <p key={dispute.id} className="muted">{dispute.resolution ? 'Dispute resolution · '+dispute.resolution : 'Dispute awaiting review · '+dispute.reason}</p>)}
      <div className="actions">
        {item.reviewed_at && !data.disputes.some(dispute => dispute.evidence_id===item.id && !dispute.resolution) && <button className="secondary" onClick={() => setDisputing(item)}>Dispute result</button>}
        {item.status!=='withdrawn' && <button className="text-button" onClick={() => setWithdrawing(item)}>Withdraw evidence</button>}
      </div>
    </article>) : <Empty title="No evidence submitted">Work artifacts and reviews will appear here as you add them.</Empty>}</Resource></section>
    {disputing && <Confirm title="Dispute this review" onClose={() => setDisputing(null)}><p>{disputing.title}</p>
      <Form button="Send dispute" submit={async fields => { await request('/verification/evidence/'+disputing.id+'/disputes','POST',{reason:str(fields,'reason')}); setDisputing(null); resource.reload(); }}>
        <Area name="reason" label="What should another reviewer reconsider?" required/>
      </Form></Confirm>}
    {withdrawing && <Confirm title="Withdraw this evidence?" onClose={() => setWithdrawing(null)}><p>You can submit a corrected version for review.</p>
      <button className="danger" disabled={action.pending} onClick={() => action.run(async () => {
        await request('/verification/evidence/'+withdrawing.id,'DELETE'); setWithdrawing(null); resource.reload();
      },'Evidence withdrawn.')}>Withdraw evidence</button><Notice error={action.notice.error}/>
    </Confirm>}
    <Notice message={action.notice.message}/>
  </>;
}

interface Discovery {
  candidates: {id:string;name:string|null;headline:string|null;evidence:Evidence[]}[];
  teams: {id:string;name:string|null;title:string|null;skills:string[];projects:{title:string;repo_url:string;submitted_at:string}[]}[];
}

export function Recruiting() {
  const [query,setQuery] = useState('');
  const [blind,setBlind] = useState(false);
  const [target,setTarget] = useState<Discovery['teams'][number] | null>(null);
  const [individual,setIndividual] = useState<Discovery['candidates'][number] | null>(null);
  const [listing,setListing] = useState('');
  const [view,setView] = useState<'both'|'individual'|'team'>('both');
  const resource = useResource<Discovery>(`/recruitment/discover?q=${encodeURIComponent(query)}&blind=${blind}`);
  const offers = useResource<Offer[]>('/recruitment/offers');
  const listings = useResource<{id:string; title:string; status:string}[]>('/recruitment/my-opportunities');
  const matches = useResource<ListingMatches>(listing ? `/recruitment/pipeline/recommendations?opportunity_id=${encodeURIComponent(listing)}` : null);
  const action = useAction();
  function addToShortlist(type: 'candidate'|'team', id: string) {
    return action.run(async () => { await request(`/recruitment/pipeline/shortlist/${type}/${id}`,'PUT',{}); },'Added to your shortlist.');
  }
  return <>
    <PageTitle title="Recruiting" description="Find consenting candidates and teams with documented work."><ActionLink to="pipeline" secondary>Open pipeline</ActionLink></PageTitle>
    <div className="form-grid filters">
      <label className="field"><span>Search skills, people or teams</span><input type="search" value={query} onChange={event => setQuery(event.target.value)}/></label>
      <label className="check"><input type="checkbox" checked={blind} onChange={event => setBlind(event.target.checked)}/>Hide names and identifying links</label>
      <label className="field"><span>Show</span><select value={view} onChange={event => setView(event.target.value as typeof view)}>
        <option value="both">Individuals and teams</option><option value="individual">Individuals</option><option value="team">Teams</option></select></label>
      <label className="field"><span>Recommendations for listing</span><select value={listing} onChange={event => setListing(event.target.value)}>
        <option value="">All consenting profiles</option>{listings.data?.filter(item => item.status === 'open').map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</select></label>
    </div>
    <Notice {...action.notice}/>{listing && matches.error && <Notice error={matches.error}/>}
    <Resource resource={resource}>{data => {
      const matchingCandidates = listing ? matches.data?.candidates.flatMap(match => data.candidates.filter(item => item.id === match.id)) || [] : data.candidates;
      const matchingTeams = listing ? matches.data?.teams.flatMap(match => data.teams.filter(item => item.id === match.id)) || [] : data.teams;
      if (listing && !matches.data && !matches.error) return <p role="status">Checking shared evidence against the listing…</p>;
      return <div className="split-layout">
      {view !== 'team' && <section><h2>Individuals</h2>{matchingCandidates.length ? matchingCandidates.map(candidate => <article className="listing" key={candidate.id}>
        <h3>{candidate.name || 'Candidate'}</h3>{candidate.headline && <p>{candidate.headline}</p>}
        <ul>{candidate.evidence.map((item,index) => <li key={index}>{item.skill_name} · {evidenceStates[item.status]}{item.reference && <> · <a href={item.reference} target="_blank" rel="noreferrer">{item.title}</a></>}</li>)}</ul>
        <MatchExplanation match={listing ? matches.data?.candidates.find(match => match.id === candidate.id) : undefined}/>
        <div className="actions"><button className="secondary" disabled={action.pending} onClick={() => addToShortlist('candidate',candidate.id)}>Shortlist candidate</button>
          <button className="button" onClick={() => setIndividual(candidate)}>Send proposal</button></div>
      </article>) : <Empty title="No matching candidates">Individuals appear after they opt in and have reviewed evidence to share.</Empty>}</section>}
      {view !== 'individual' && <section><h2>Established teams</h2>{matchingTeams.length ? matchingTeams.map(team => <article className="listing" key={team.id}>
        <h3>{team.name || 'Consenting team'}</h3>{team.title && <p>{team.title}</p>}{team.skills.length > 0 && <p>Members’ shared project evidence · {team.skills.join(', ')}</p>}
        {team.projects.map(project => <p key={project.submitted_at}><a href={project.repo_url} target="_blank" rel="noreferrer">{project.title}</a> · {dates(project.submitted_at)}</p>)}
        <MatchExplanation match={listing ? matches.data?.teams.find(match => match.id === team.id) : undefined}/>
        <div className="actions"><button className="secondary" disabled={action.pending} onClick={() => addToShortlist('team',team.id)}>Shortlist team</button>
          <button className="button" onClick={() => setTarget(team)}>Send team offer</button></div>
      </article>) : <Empty title="No matching teams">Teams appear after all members opt in and the team submits a project.</Empty>}</section>}
    </div>; }}</Resource>
    <section className="section"><h2>Recruitment activity</h2><Resource resource={offers}>{items => items.length ? items.map(item => <TextRow key={item.id} title={item.title} subtitle={label(item.status)}/>) : <Empty title="No recruitment offers sent">Team responses appear here once you send an offer.</Empty>}</Resource></section>
    {individual && <OfferCandidate candidate={individual} listingId={listing} onClose={() => setIndividual(null)}/>}
    {target && <Confirm title={'Send an offer to '+(target.name || 'this team')} onClose={() => setTarget(null)}>
      <Form button="Send offer" submit={async fields => { await request('/recruitment/offers','POST',{team_id:target.id,opportunity_id:listing || null,engagement_type:str(fields,'engagement_type'),title:str(fields,'title'),message:str(fields,'message'),compensation:str(fields,'compensation')}); offers.reload(); setTarget(null); }}>
        <Select name="engagement_type" label="Engagement type" choices={ [['project_contract','Project contract'],['group_internship','Group internship'],['whole_team_hire','Whole-team hire']] }/>
        <Field name="title" label="Offer title" required max={100}/><Field name="compensation" label="Compensation terms" max={200}/><Area name="message" label="Message to the team" required max={3000}/>
      </Form>
    </Confirm>}
  </>;
}

interface RecruiterRequest { user_id:string; organisation:string; email:string; website:string; justification:string; requested_at:string }

export function ReviewQueue() {
  const review = useResource<{evidence:Evidence[];disputes:Dispute[]}>('/verification/review');
  const recruiters = useResource<RecruiterRequest[]>('/recruitment/verification/queue');
  const action = useAction();
  return <>
    <PageTitle title="Reviews" description="Review supporting records and document the basis for each decision."/>
    <section className="section"><h2>Skill evidence</h2><Resource resource={review}>{data => data.evidence.length ? data.evidence.map(item => <article className="listing narrow" key={item.id}>
      <h3>{item.title} · {item.skill_name}</h3><p className="preserve">{item.limitations}</p>
      {item.record_summary && item.record_date && <p className="preserve">Cohertia record · {dates(item.record_date)} · {item.record_summary}</p>}
      {item.reference && <a href={item.reference} target="_blank" rel="noreferrer">Inspect supporting evidence</a>}
      <Form button="Record evidence review" submit={async fields => { await request('/verification/evidence/'+item.id+'/review','POST',{outcome:str(fields,'outcome'),notes:str(fields,'notes')}); review.reload(); }}>
        <Select name="outcome" label="Outcome" choices={ [['supported','Evidence-supported'],...(item.source==='assessment' ? [['assessment_verified','Assessment-verified']] as const : []),...(item.source==='project' ? [['project_demonstrated','Demonstrated through a project']] as const : []),['withdrawn','Insufficient evidence']] }/>
        <Area name="notes" label="What was inspected and what does it establish? Describe limitations." required/>
      </Form>
    </article>) : <Empty title="No pending evidence reviews"/>}</Resource></section>
    <section className="section"><h2>Disputes</h2><Resource resource={review}>{data => data.disputes.length ? data.disputes.map(item => <article className="listing narrow" key={item.id}>
      <h3>{item.title}</h3><p>{item.reason}</p>
      {item.record_summary && item.record_date && <p className="preserve">Cohertia record · {dates(item.record_date)} · {item.record_summary}</p>}
      {item.reference && <a href={item.reference} target="_blank" rel="noreferrer">Open evidence</a>}{item.review_notes && <p>Original review · {item.review_notes}</p>}
      <Form button="Resolve dispute" submit={async fields => { await request('/verification/disputes/'+item.id+'/resolve','POST',{resolution:str(fields,'resolution'),withdraw:fields.has('withdraw')}); review.reload(); }}>
        <Area name="resolution" label="Resolution and rationale" required/><label className="check"><input type="checkbox" name="withdraw"/> Withdraw evidence</label>
      </Form>
    </article>) : <Empty title="No open disputes"/>}</Resource></section>
    <section className="section"><h2>Organisation verification</h2><Resource resource={recruiters}>{items => items.length ? items.map(item => <article className="listing narrow" key={item.user_id}>
      <h3>{item.organisation}</h3><p>{item.email} · {dates(item.requested_at)}</p><p className="preserve">{item.justification}</p><a href={item.website} target="_blank" rel="noreferrer">Inspect organisation website</a>
      <div className="actions">{(['approved','declined'] as const).map(decision => <button className={decision==='approved' ? 'button' : 'secondary'} key={decision} disabled={action.pending} onClick={() => action.run(async () => { await request('/recruitment/verification/'+item.user_id,'POST',{decision}); recruiters.reload(); },'Verification decision recorded.')}>{decision==='approved' ? 'Approve organisation' : 'Decline request'}</button>)}</div>
    </article>) : <Empty title="No pending verification requests"/>}</Resource><Notice {...action.notice}/></section>
  </>;
}
