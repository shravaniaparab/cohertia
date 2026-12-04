import { useState } from 'react';
import { request } from '../api';
import { Account } from '../types';
import { Field, Form, Notice, PageTitle, Resource, TextRow, useAction, useResource } from '../components/UI';

interface EmailResponse { message: string }

export function VerifyEmail({ account, reload }: { account: Account; reload: () => Promise<Account | null> }) {
  const action = useAction();
  const [accepted,setAccepted] = useState('');
  return <div className="narrow stack">
    <PageTitle title="Confirm your email" description={account.email}/>
    <p>Open your verification link and confirm it while signed in. Check spam or junk, and make sure the address is correct.</p>
    <button className="button" disabled={action.pending} onClick={() => action.run(async () => {
      setAccepted('');
      const result = await request<EmailResponse>('/auth/resend','POST',{email:account.email});
      setAccepted(result.message);
    })}>Send a new verification link</button>
    <button className="secondary" disabled={action.pending} onClick={() => action.run(async () => {
      const next = await reload();
      if (next && !next.verified) setAccepted('Verification is still pending. Open the link in your inbox.');
    })}>Check verification status</button>
    <Notice message={accepted}/><Notice {...action.notice}/>
    {account.has_password && <details>
      <summary>Change this email address</summary>
      <Form button="Update email and request a new link" submit={async fields => {
        const result = await request<{email:string;accepted:boolean}>('/auth/unverified-email','PUT',{
          email:fields.get('email'),password:fields.get('password'),
        });
        await reload();
        setAccepted(result.accepted ? 'Address updated. Our email provider accepted the verification message.'
          : 'Address updated. Email delivery could not be confirmed. Use the resend button if the link does not arrive.');
      }}>
        <Field name="email" label="New email address" type="email" autoComplete="email" required/>
        <Field name="password" label="Current password" type="password" autoComplete="current-password" required max={128}/>
      </Form>
    </details>}
    <a href="#login">Return to sign in</a>
  </div>;
}

interface Session { id:string; created_at:number; expires_at:number; current:0|1 }

export function SessionSettings() {
  const sessions = useResource<Session[]>('/auth/sessions');
  const action = useAction();
  return <section className="section narrow"><h2>Active sessions</h2>
    <Resource resource={sessions}>{items => items.map(session => <TextRow key={session.id}
      title={session.current ? 'This session' : 'Another session'}
      subtitle={'Signed in ' + new Date(session.created_at * 1000).toLocaleString()}>
      {!session.current && <button className="secondary" disabled={action.pending} onClick={() => action.run(async () => {
        await request('/auth/sessions/'+session.id,'DELETE'); sessions.reload();
      },'Session signed out.')}>Sign out this session</button>}
    </TextRow>)}</Resource><Notice {...action.notice}/>
  </section>;
}

const topics = {collaboration:'Team and project updates', recruitment:'Recruitment proposals and activity', deadlines:'Upcoming registration deadlines for saved challenges'} as const;
type Preferences = Record<keyof typeof topics, boolean>;

export function EmailPreferences() {
  const preferences = useResource<Preferences>('/auth/notification-preferences');
  return <section className="section narrow"><h2>Email preferences</h2>
    <p>Account verification, recovery and sign-in alerts stay enabled.</p>
    <Resource resource={preferences}>{value => <Form success="Email preferences saved." submit={async fields => {
      await request('/auth/notification-preferences','PUT',Object.fromEntries(Object.keys(topics).map(key => [key, fields.has(key)])));
      preferences.reload();
    }}>
      {(Object.keys(topics) as (keyof typeof topics)[]).map(key => <label className="check" key={key}>
        <input type="checkbox" name={key} defaultChecked={value[key]}/> {topics[key]}
      </label>)}
    </Form>}</Resource>
  </section>;
}
