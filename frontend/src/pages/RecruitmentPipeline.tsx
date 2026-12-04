import { dates, label, request } from '../api';
import { Area, Confirm, Empty, Field, Form, Notice, PageTitle, Resource, Select, str, useAction, useResource } from '../components/UI';

const stages = [['shortlisted','Shortlisted'],['contacted','Contacted'],['interviewing','Interviewing'],
  ['offer_extended','Offer extended'],['hired','Hired'],['archived','Archived']] as const;

interface Offer {
  id:string; org_name:string; title:string; compensation:string; message:string; status:string; created_at:string;
  direction:'sent'|'received'; candidate_name:string|null;
}

export interface ListingMatch { id:string; covered_skills:string[]; missing_skills:string[]; reason:string }
export interface ListingMatches { candidates:ListingMatch[]; teams:ListingMatch[] }

export function MatchExplanation({ match }: { match?: ListingMatch }) {
  if (!match) return null;
  return <ul className="rationale"><li>Reviewed skills match {match.covered_skills.join(', ')}.</li>
    {match.missing_skills.length > 0 && <li>No shared evidence for {match.missing_skills.join(', ')}.</li>}</ul>;
}

export function OfferCandidate({ candidate, listingId, onClose }: { candidate:{id:string; name:string|null}; listingId:string; onClose:() => void }) {
  return <Confirm title={'Send a proposal to '+(candidate.name || 'this candidate')} onClose={onClose}>
    <Form button="Send individual proposal" submit={async fields => {
      await request('/recruitment/pipeline/individual-offers','POST',{candidate_id:candidate.id, opportunity_id:listingId || null,
        title:str(fields,'title'),compensation:str(fields,'compensation'),message:str(fields,'message')}); onClose();
    }}><Field name="title" label="Proposal title" max={100} required/><Field name="compensation" label="Compensation terms" max={200}/>
      <Area name="message" label="Message to the candidate" max={3000} required/></Form>
  </Confirm>;
}

function IndividualOffers({ direction }: { direction:'sent'|'received' }) {
  const resource = useResource<Offer[]>('/recruitment/pipeline/individual-offers');
  const action = useAction();
  return <section className="section"><h2>{direction === 'sent' ? 'Sent individual proposals' : 'Individual recruitment proposals'}</h2>
    <Notice {...action.notice}/><Resource resource={resource}>{items => {
      const visible = items.filter(item => item.direction === direction);
      return visible.length ? visible.map(item => <article className="listing" key={item.id}>
        <h3>{item.title}</h3><p>{item.candidate_name || item.org_name} · {label(item.status)} · {dates(item.created_at)}</p>
        <p className="preserve">{item.message}</p>{item.compensation && <p>{item.compensation}</p>}
        {item.status === 'pending' && <div className="actions">{direction === 'received' ? (['accepted','declined'] as const).map(decision =>
          <button key={decision} className={decision === 'accepted' ? 'button' : 'secondary'} disabled={action.pending} onClick={() => action.run(async () => {
            await request(`/recruitment/pipeline/individual-offers/${item.id}/decision`,'POST',{decision}); resource.reload();
          },'Your response was recorded.')}>{decision === 'accepted' ? 'Accept proposal' : 'Decline proposal'}</button>)
          : <button className="secondary" disabled={action.pending} onClick={() => action.run(async () => {
            await request(`/recruitment/pipeline/individual-offers/${item.id}`,'DELETE'); resource.reload();
          },'Proposal withdrawn.')}>Withdraw proposal</button>}</div>}
      </article>) : <Empty title={direction === 'sent' ? 'No individual proposals sent' : 'No individual proposals received'}/>;
    }}</Resource></section>;
}

export function CandidateOffers() {
  return <><PageTitle title="Recruitment proposals" description="Review offers from verified recruiters and choose how to respond."/><IndividualOffers direction="received"/></>;
}

interface Shortlisted { target_id:string; target_type:'candidate'|'team'; name:string; stage:string; notes:string }

export function RecruitmentPipeline() {
  const resource = useResource<Shortlisted[]>('/recruitment/pipeline/shortlist');
  const action = useAction();
  return <><PageTitle title="Recruitment pipeline" description="Track consenting individuals and teams you have shortlisted."/>
    <Notice {...action.notice}/><Resource resource={resource}>{items => items.length ? items.map(item => {
      const path = `/recruitment/pipeline/shortlist/${item.target_type}/${item.target_id}`;
      return <article className="listing narrow" key={path}><h2>{item.name}</h2><p>{label(item.target_type)}</p>
        <Form button="Save stage" success="Pipeline entry saved." submit={async fields => {
          await request(path,'PUT',{stage:str(fields,'stage'),notes:str(fields,'notes')}); resource.reload();
        }}><Select name="stage" label="Pipeline stage" choices={stages} value={item.stage}/>
          <Area name="notes" label="Private notes" value={item.notes} max={2000}/></Form>
        <button className="secondary" disabled={action.pending} onClick={() => action.run(async () => {
          await request(path,'DELETE'); resource.reload();
        },'Removed from your shortlist.')}>Remove</button>
      </article>;
    }) : <Empty title="No shortlisted candidates or teams"/>}</Resource><IndividualOffers direction="sent"/>
  </>;
}
