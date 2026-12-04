import { useState } from 'react';
import { ActionLink, Brand, Empty, Field, Form, PageTitle, Resource, str, useResource } from '../components/UI';
import { dates, label } from '../api';

interface PublicChallenge {
  id:string; title:string; summary:string; domain:string; organiser:string; source_platform:string; official_url:string;
  registration_url:string|null; status:string; freshness_warning:string|null; registration_deadline:string|null;
  submission_deadline:string|null; last_verified_at:string|null; eligibility:string|null; team_min:number|null; team_max:number|null;
}

function ChallengeLinks({ item }: { item: PublicChallenge }) {
  return <div className="actions">
    <a href={item.official_url} target="_blank" rel="noreferrer">Original challenge</a>
    {item.registration_url && item.status !== 'archived' && item.status !== 'registration_closed' &&
      <a href={item.registration_url} target="_blank" rel="noreferrer">Official registration</a>}
  </div>;
}

export function PublicChallengeList({ preview = false }: { preview?: boolean }) {
  const [filters,setFilters] = useState('');
  const listings = useResource<PublicChallenge[]>(preview ? '/public/challenges?limit=3' : '/public/challenges'+filters);
  return <>
    {!preview && <Form button="Search challenges" submit={async fields => {
      const params = new URLSearchParams({q:str(fields,'q'),archived:String(fields.has('archived'))});
      setFilters('?'+params.toString());
    }}>
      <Field name="q" label="Search title, organiser, or domain" type="search" max={150}/>
      <label className="check"><input name="archived" type="checkbox"/> Show archived challenges</label>
    </Form>}
    <Resource resource={listings}>{items => items.length ? <div className={preview ? 'public-challenge-grid' : 'stack'}>
      {items.map(item => <article className="listing" key={item.id}>
        <p className="muted">{item.domain} · {item.status === 'active' ? 'Open' : label(item.status)}</p>
        <h3>{item.title}</h3><p>{item.source_platform}{item.organiser && ' · Organised by '+item.organiser}</p>
        {item.summary && <p>{item.summary}</p>}
        {!preview && <div className="stack">
          {item.registration_deadline && <p>Registration deadline · {new Date(item.registration_deadline).toLocaleString()}</p>}
          {item.submission_deadline && <p>Submission deadline · {new Date(item.submission_deadline).toLocaleString()}</p>}
          <p>Eligibility · {item.eligibility || 'See the official listing'}</p>
          {(item.team_min || item.team_max) && <p>Team size · {item.team_min === null ? 'Up to '+item.team_max :
            item.team_max === null ? 'At least '+item.team_min : item.team_min+'–'+item.team_max}</p>}
          {item.last_verified_at && <p>Source reviewed · {dates(item.last_verified_at)}</p>}
          {item.freshness_warning && <p>{item.freshness_warning}</p>}
        </div>}
        <ChallengeLinks item={item}/>
      </article>)}
    </div> : <Empty title={preview ? 'No current listings have been reviewed yet' : 'No challenges match your search'}>
      Reviewed listings appear here as they become available. The archive includes previous challenges for reference.
    </Empty>}</Resource>
  </>;
}

export function PublicHeader() {
  return <header className="public-header"><Brand/><nav aria-label="Public navigation">
    <a href="#explore">Challenges</a><a href="#partnerships">Partnerships</a><a href="#login">Sign in</a>
    <ActionLink to="register">Join Cohertia</ActionLink>
  </nav></header>;
}

export function PublicFooter() {
  return <footer className="public-footer"><Brand/><nav aria-label="About Cohertia">
    <a href="#contact">Contact</a><a href="#privacy">Privacy</a><a href="#terms">Terms of service</a>
  </nav></footer>;
}

export function PublicExplore() {
  return <div className="landing"><PublicHeader/><main className="public-page stack">
    <PageTitle title="Explore hackathon challenges" description="Browse reviewed official listings. Register and submit through each challenge’s organiser."/>
    <PublicChallengeList/><p><a href="#login">Sign in</a> to save challenges or find teammates on Cohertia.</p>
  </main><PublicFooter/></div>;
}

export function PublicInformation({ page }: { page:'privacy'|'terms'|'contact' }) {
  const info = useResource<{operator:string|null;support_email:string|null}>('/public/information');
  const title = page === 'privacy' ? 'Privacy policy' : page === 'terms' ? 'Terms of service' : 'Contact Cohertia';
  return <div className="landing"><PublicHeader/><main className="public-page narrow stack">
    <PageTitle title={title}/>
    {page === 'privacy' && <>
      <h2>Account and profile data</h2><p>Cohertia stores your account details, profile, workspace activity, and security records. We use them to operate your account, recommend challenges and teammates, and keep shared projects available to members.</p>
      <h2>Who can see your work</h2><p>Your team can access its shared workspace. Candidate and evidence discovery depend on your sharing settings. Team discovery requires every current member’s consent. Reviewers can access the material submitted for their review.</p>
      <h2>Email and connected services</h2><p>Our email provider receives the address and content needed to send Cohertia messages. When you connect a sign-in provider, we use its account identifier and the information you permit us to retrieve. Public external listings may take you to services that have their own policies.</p>
      <h2>Account controls</h2><p>In Settings you can change visibility and optional email preferences, revoke sessions, disconnect an account, or delete your Cohertia account. Some shared project records and limited operational records are retained so other participants can continue their work.</p>
    </>}
    {page === 'terms' && <>
      <h2>Using Cohertia</h2><p>Keep your account and affiliation information accurate. Share material you have permission to use and respect other participants’ privacy and work.</p>
      <h2>Events and opportunities</h2><p>External organisers and employers set their own rules, eligibility, deadlines and application procedures. Check their official pages before applying or registering.</p>
      <h2>Team and recruitment decisions</h2><p>Review a proposal before accepting it. Matching and skill overlap help you find possible collaborators and opportunities. Cohertia cannot guarantee a team, selection, or employment outcome.</p>
    </>}
    <Resource resource={info}>{item => <>
      {item.operator && <p>Operated by {item.operator}.</p>}
      {item.support_email ? <p>For support or privacy requests, email <a href={'mailto:'+item.support_email}>{item.support_email}</a>.</p>
        : <p>A support address has yet to be configured for this instance.</p>}
    </>}</Resource>
  </main><PublicFooter/></div>;
}
