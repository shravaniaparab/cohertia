import { useState } from 'react';
import { dates, label, request, split } from '../api';
import { Matching } from '../types';
import { Area, Empty, Field, Form, Notice, PageTitle, Resource, Select, str, useAction, useResource } from '../components/UI';

const categories = [['external_hackathon','External hackathons'],['partner_hackathon','Cohertia partner hackathons'],
  ['open_practice','Open practice'],['community_project','Community projects'],['user_proposed','User-proposed projects']] as const;
const formats = [['online','Online'],['in_person','In person'],['hybrid','Hybrid']] as const;
const statuses = [['active','Open for registration'],['upcoming','Upcoming'],['registration_closed','Registration closed'],
  ['check_source','Check official source'],['archived','Archived']] as const;
const milestones = [['registration_opens_at','Registration opens'],['registration_deadline','Registration closes'],
  ['submission_deadline','Submission deadline'],['event_ends_at','Event ends'],['published_at','Published']] as const;

interface Listing {
  id:string; title:string; summary:string; domain:string; source_platform:string; organiser:string|null;
  category:string; status:string; official_url:string|null; registration_url:string|null; format:string|null;
  eligibility:string|null; prize:string|null; team_min:number|null; team_max:number|null;
  deadline:string|null; last_verified_at:string|null; freshness_warning:string|null;
  official_skills:string[]; suggested_skills:string[]; reasons:string[]; saved:boolean;
  registration_opens_at:string|null; registration_deadline:string|null; submission_deadline:string|null;
  event_ends_at:string|null; published_at:string|null;
  archived?:boolean;
  native_event?:boolean;
}

function displayTime(value: string) {
  return new Date(value).toLocaleString(undefined, {dateStyle:'medium', timeStyle:'short'});
}

function OfficialLinks({ listing }: { listing: Pick<Listing, 'official_url' | 'registration_url'> }) {
  return <div className="actions">
    {listing.official_url && <a className="button secondary" href={listing.official_url} rel="noreferrer" target="_blank">Original listing</a>}
    {listing.registration_url && <a href={listing.registration_url} rel="noreferrer" target="_blank">Official registration page</a>}
  </div>;
}

function ListingCard({ item, reload, matching, refreshMatching, teamId }: { item: Listing; reload: () => void;
    matching?: Matching; refreshMatching: () => void; teamId: string | null }) {
  const action = useAction();
  const [matchingMessage,setMatchingMessage] = useState('');
  const external = item.category === 'external_hackathon';
  const interested = matching?.challenge_interests.find(interest => interest.hackathon_id === item.id);
  const matchable = item.status !== 'archived' && (!external || Boolean(item.last_verified_at));
  const minimum = Math.max(2,item.team_min ?? 2);
  const maximum = Math.min(6,item.team_max ?? 6);
  return <article className="listing">
    <p className="muted">{categories.find(([key]) => key === item.category)?.[1]} · {item.domain} · {statuses.find(([key]) => key === item.status)?.[1]}</p>
    <h2>{item.title}</h2>
    <p><strong>Source</strong> · {item.source_platform} {item.organiser && <>· <strong>Organiser</strong> · {item.organiser}</>}</p>
    {item.summary && <p className="preserve">{item.summary}</p>}
    <dl className="challenge-details">
      {external && <><dt>Format</dt><dd>{formats.find(([key]) => key === item.format)?.[1] || 'Unspecified'}</dd>
        <dt>Eligibility</dt><dd>{item.eligibility || 'See original listing'}</dd>
        <dt>Team size</dt><dd>{item.team_min && item.team_max ? `${item.team_min}–${item.team_max}` : item.team_min ? `At least ${item.team_min}` : item.team_max ? `Up to ${item.team_max}` : 'Unspecified'}</dd></>}
      {milestones.map(([key, title]) => item[key] ? <div className="challenge-detail" key={key}><dt>{title}</dt><dd>{displayTime(item[key])}</dd></div> : null)}
      {item.deadline && !item.submission_deadline && <><dt>Deadline</dt><dd>{dates(item.deadline)}</dd></>}
      {item.prize && <><dt>Official prize</dt><dd>{item.prize}</dd></>}
      {item.last_verified_at && <><dt>Source reviewed</dt><dd>{dates(item.last_verified_at)}</dd></>}
    </dl>
    {item.official_skills.length > 0 && <p><strong>Official skills</strong> · {item.official_skills.join(', ')}</p>}
    {item.suggested_skills.length > 0 && <p><strong>Suggested skills</strong> · {item.suggested_skills.join(', ')}</p>}
    {item.reasons.length > 0 && <ul className="rationale">{item.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>}
    {item.freshness_warning && <Notice message={item.freshness_warning}/>}
    {external && <><p className="muted">Register and submit through the original organiser’s process. {item.status === 'archived' && 'This listing is retained for reference and practice.'}</p><OfficialLinks listing={item}/></>}
    {item.native_event && <a className="button secondary" href={`#event/${item.id}`}>Open event and registration</a>}
    {matchable && minimum <= maximum && matching && !matching.team_id && <div className="section narrow">
      {!interested ? <Form button="Join challenge matching" submit={async fields => {
        await request(`/matching/challenges/${item.id}/interest`,'PUT',{team_size:Number(str(fields,'team_size'))}); refreshMatching();
      }}><Field name="team_size" label="Preferred team size" type="number" value={Math.max(minimum,Math.min(maximum,matching.team_size ?? minimum))} required min={minimum} max={maximum}/></Form>
      : <div className="actions">
        <button className="button" disabled={action.pending || matching.proposals.some(proposal => proposal.status === 'pending')} onClick={() => action.run(async () => {
          const outcome = await request<{message?:string}>(`/matching/search?challenge_id=${item.id}`,'POST'); refreshMatching();
          setMatchingMessage(outcome.message || 'A proposal is available in Find teammates.');
        })}>Find teammates for this challenge</button>
        <button className="secondary" disabled={action.pending} onClick={() => action.run(async () => {
          await request(`/matching/challenges/${item.id}/interest`,'DELETE'); refreshMatching();
        },'You left matching for this challenge.')}>Leave challenge matching</button>
      </div>}
      {matchingMessage && <p role="status">{matchingMessage}</p>}
    </div>}
    {teamId && matching?.team_id === teamId && matchable && <p><a href="#projects">Choose a challenge in your team project settings</a></p>}
    <div className="actions"><button className="secondary" disabled={action.pending} onClick={() => action.run(async () => {
      await request(`/challenges/${item.id}/saved`, item.saved ? 'DELETE' : 'PUT'); reload();
    })}>{item.saved ? 'Remove saved challenge' : 'Save challenge'}</button></div><Notice {...action.notice}/>
  </article>;
}

function SubmitListing({ close }: { close: () => void }) {
  const [submitted, setSubmitted] = useState(false);
  return <section className="section narrow" aria-label="Suggest an official listing">
    {submitted ? <><Notice message="The official link is awaiting source review."/><button className="secondary" onClick={close}>Done</button></> : <Form button="Submit for review" submit={async fields => {
      const data = Object.fromEntries(['title','source_platform','organiser','domain','summary','official_url','eligibility','prize'].map(key => [key, str(fields,key)]));
      await request('/challenges/submissions','POST',{...data, registration_url:str(fields,'registration_url') || null,
        format:str(fields,'format') || null, official_skills:split(str(fields,'official_skills')), suggested_skills:split(str(fields,'suggested_skills')),
        team_min:Number(str(fields,'team_min')) || null, team_max:Number(str(fields,'team_max')) || null, archived:fields.has('archived'),
        ...Object.fromEntries(milestones.map(([key]) => [key, str(fields,key) ? new Date(str(fields,key)).toISOString() : null]))});
      setSubmitted(true);
    }}>
      <Field name="official_url" label="Official challenge URL" type="url" required max={1000}/>
      <Field name="title" label="Official title" required max={100}/><Field name="source_platform" label="Platform hosting the listing" required max={100}/>
      <Field name="organiser" label="Responsible organiser" required max={100}/><Field name="domain" label="Domain" required max={100}/>
      <Area name="summary" label="Short summary you have permission to share" max={1000}/>
      <Field name="registration_url" label="Official registration URL" type="url" max={1000}/>
      <Select name="format" label="Event format" choices={ [['','Unspecified'],...formats] }/>
      <Area name="eligibility" label="Published eligibility" max={500}/><Field name="prize" label="Official prize" max={160}/>
      <Field name="official_skills" label="Official skills, separated by commas" max={500}/>
      <Field name="suggested_skills" label="Suggested skills, separated by commas" max={500}/>
      <div className="form-grid"><Field name="team_min" label="Minimum team size" type="number" min={1} max={100}/>
        <Field name="team_max" label="Maximum team size" type="number" min={1} max={100}/></div>
      <p className="muted">Enter official times converted to your local time zone.</p>
      <div className="form-grid">{milestones.map(([key, title]) => <Field name={key} key={key} label={title} type="datetime-local"/>)}</div>
      <label className="check"><input type="checkbox" name="archived"/> The official source confirms the event has ended</label>
    </Form>}
  </section>;
}

export function ChallengeDiscovery({ teamId = null }: { teamId?: string | null }) {
  const [filters, setFilters] = useState(teamId ? `?team_id=${encodeURIComponent(teamId)}&recommended=true` : '');
  const [suggesting, setSuggesting] = useState(false);
  const resource = useResource<Listing[]>('/challenges' + filters);
  const matching = useResource<Matching>('/matching');
  return <>
    <PageTitle title={teamId ? 'Challenges for your team' : 'Discover challenges'} description="Explore reviewed official listings and projects from the Cohertia community.">
      <button className="secondary" onClick={() => setSuggesting(!suggesting)}>{suggesting ? 'Close suggestion' : 'Suggest an official link'}</button>
    </PageTitle>
    {suggesting && <SubmitListing close={() => setSuggesting(false)}/>}
    <Form button="Apply filters" submit={async fields => {
      const params = new URLSearchParams();
      if (teamId) params.set('team_id',teamId);
      for (const key of ['q','source','domain','skill','eligibility','format','category','status']) {
        const value = str(fields,key);
        if (value) params.set(key,value);
      }
      const before = str(fields,'before');
      if (before) {
        const date = new Date(before + 'T00:00'); date.setDate(date.getDate() + 1);
        params.set('before',date.toISOString());
      }
      for (const option of ['saved','recommended']) if (fields.has(option)) params.set(option,'true');
      setFilters('?' + params.toString());
    }}>
      <div className="form-grid">
        <Field name="q" label="Search challenges" type="search" max={150}/><Field name="source" label="Source platform" max={100}/>
        <Field name="domain" label="Domain" max={100}/><Field name="skill" label="Skill" max={100}/><Field name="eligibility" label="Eligibility" max={100}/>
        <Select name="category" label="Category" choices={ [['','All categories'],...categories] }/>
        <Select name="format" label="Format" choices={ [['','All formats'],...formats] }/>
        <Select name="status" label="Availability" choices={ [['','Any status'],...statuses] }/>
        <Field name="before" label="Deadline on or before" type="date"/>
      </div>
      <div className="actions"><label className="check"><input name="saved" type="checkbox"/> Saved only</label>
        <label className="check"><input name="recommended" type="checkbox" defaultChecked={Boolean(teamId)}/> Recommended for {teamId ? 'my team' : 'me'}</label></div>
    </Form>
    <section className="section"><Resource resource={resource}>{items => items.length ? items.map(item => <ListingCard key={item.id} item={item} reload={resource.reload} matching={matching.data} refreshMatching={matching.reload} teamId={teamId}/>)
      : <Empty title="No matching challenges">Try fewer filters, browse archived challenges, or suggest an official link.</Empty>}</Resource></section>
  </>;
}

export function ProjectChallenge({ id }: { id: string }) {
  const resource = useResource<Listing>('/challenges/'+ id);
  return <Resource resource={resource}>{item => <section className="section"><h2>{item.title}</h2>
    <p>{item.source_platform}{item.organiser ? ` · ${item.organiser}` : ''}</p>
    {item.official_skills.length > 0 && <p>Official skills · {item.official_skills.join(', ')}</p>}
    {item.eligibility && <p>Eligibility · {item.eligibility}</p>}
    {item.submission_deadline && <p>Official submission deadline · {displayTime(item.submission_deadline)}</p>}
    {item.official_url && <><OfficialLinks listing={item}/><p>Send your official entry through the organiser. Cohertia records your team’s work here.</p></>}
    {item.native_event && <a className="button secondary" href={`#event/${item.id}`}>Open event and registration</a>}
  </section>}</Resource>;
}

export function ChallengeReview() {
  const resource = useResource<{id:string; listing:Listing}[]>('/challenges/submissions/review');
  return <><PageTitle title="External challenge review" description="Check the original listing, organiser, dates, and permission to share the summary before approving."/>
    <Resource resource={resource}>{items => items.length ? items.map(({id,listing}) => <article className="listing narrow" key={id}>
      <h2>{listing.title}</h2><p>{listing.source_platform} · {listing.organiser} · {listing.domain}</p><p>{listing.summary}</p>
      <p>{listing.eligibility} {listing.prize}</p>
      <p>{listing.official_skills.join(', ')} {listing.suggested_skills.join(', ')}</p>
      {listing.archived && <p>Submitted as an archived event</p>}
      {milestones.map(([key,title]) => listing[key] ? <p key={key}>{title} · {displayTime(listing[key])}</p> : null)}
      <OfficialLinks listing={listing}/>
      <Form button="Record decision" submit={async fields => {
        await request(`/challenges/submissions/${id}/review`,'POST',{decision:str(fields,'decision'),notes:str(fields,'notes')}); resource.reload();
      }}><Select name="decision" label="Decision" choices={ [['approved','Approve'],['declined','Decline']] }/>
        <Area name="notes" label="Source and permission checks" required max={2000}/></Form>
    </article>) : <Empty title="No pending challenge submissions"/>}</Resource></>;
}
