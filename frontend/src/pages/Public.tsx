import { ArrowDownRight, BriefcaseBusiness, Github, Layers3, Network, ScanLine } from 'lucide-react';
import { go, request } from '../api';
import { Account } from '../types';
import { ActionLink, Brand, Field, Form, Notice, useResource } from '../components/UI';
import { PublicChallengeList, PublicFooter, PublicHeader } from './PublicDiscovery';

export function Landing() {
  const journey = [
    [Network,'Find your team','Meet collaborators with complementary skills, shared interests, and time to build.'],
    [Layers3,'Build real projects','Choose a challenge or bring an idea. Turn it into a project your team can ship together.'],
    [ScanLine,'Demonstrate your skills','Keep a record of the work you contributed, with evidence people can review.'],
    [BriefcaseBusiness,'Discover opportunities','Explore roles based on your interests and share your work with verified recruiters on your terms.'],
  ] as const;
  return <div className="landing">
    <PublicHeader/>
    <main id="main">
      <section className="hero">
        <div className="hero-content">
          <h1>Find your team. <em>Build something real.</em></h1>
          <p>Cohertia connects people around real projects. Find teammates whose skills complement yours, turn your contributions into professional evidence, and discover opportunities that fit your work.</p>
          <div className="actions"><ActionLink to="explore">Explore challenges</ActionLink><ActionLink to="register" secondary>Create an account</ActionLink></div>
        </div>
        <div className="hero-art" aria-hidden="true"><div className="art-grid"/><div className="art-orbit large"/><div className="art-orbit small"/><div className="art-node a"/><div className="art-node b"/><div className="art-node c"/><div className="art-node d"/><div className="art-center"><span/><span/><span/></div><ArrowDownRight size={30} className="art-arrow"/></div>
      </section>
      <section className="journey" aria-labelledby="journey-title">
        <h2 id="journey-title">How Cohertia works</h2>
        <div className="journey-grid">{journey.map(([Icon,title,text]) => <article key={title}><Icon size={22} aria-hidden="true"/><h3>{title}</h3><p>{text}</p></article>)}</div>
      </section>
      <section className="public-section">
        <div className="section-heading"><h2>Reviewed hackathon challenges</h2><ActionLink to="explore" secondary>Browse all challenges</ActionLink></div>
        <PublicChallengeList preview/>
      </section>
      <section className="public-section"><h2>Ways to use Cohertia</h2><div className="public-challenge-grid">
        <article><h3>Builders</h3><p>Discover challenges, meet teammates with complementary skills, and record the work you contribute to a shared project.</p><a href="#register">Start a builder profile</a></article>
        <article><h3>Recruiters</h3><p>After affiliation review, publish opportunities and find people and teams who choose to share evidence of their work.</p><a href="#register">Set up a recruiter account</a></article>
        <article><h3>Organisers</h3><p>Apply to host an event, manage registrations and submissions, or ask Cohertia about a partnership.</p><a href="#partnerships">Explore partnerships</a></article>
      </div></section>
      <section className="public-section"><h2>Frequently asked questions</h2>
        <details><summary>How does team matching work?</summary><p>Cohertia compares skills, preferred team size, interests, commitment and working hours. You choose whether to accept a proposal before a team forms.</p></details>
        <details><summary>Where do I register for an external hackathon?</summary><p>Use the official registration link from the listing. Team matching and project activity in Cohertia are separate from external registration.</p></details>
        <details><summary>What can recruiters see?</summary><p>Your profile and eligible evidence appear only after you choose to share them. Every current team member must consent before a submitted project can appear in team discovery.</p></details>
        <details><summary>How do organisations publish an event?</summary><p>Create an organiser account and provide evidence of your affiliation. An approved organiser can publish native events. External organisations can also submit a partnership request.</p></details>
      </section>
    </main>
    <PublicFooter/>
  </div>;
}

export function AuthPage({ route, account, reload }: { route: string; account: Account | null; reload: () => Promise<Account | null> }) {
  const providers = useResource<Record<string, boolean>>('/auth/providers');
  const [mode, token] = route.split('/');
  const verifying = mode === 'verify' && Boolean(token);
  const needsLogin = verifying && !account;
  const register = mode === 'register';
  const forgot = mode === 'forgot';
  const resetting = mode === 'reset' && Boolean(token);
  const resend = mode === 'resend';
  const denied = mode.startsWith('oauth-');
  const titles: Record<string,string> = { register:'Create your account', login:'Welcome back', forgot:'Reset your password', reset:'Choose a new password', verify:'Verify your email', resend:'Request a verification link' };
  const errors: Record<string,string> = {
    'oauth-error':'Authorization couldn’t be completed. Try again or choose a different sign-in method.',
    'oauth-existing':'This email belongs to an existing account. Sign in first, then link the provider from Settings.',
    'oauth-email':'The provider did not return a verified email. Verify your address with the provider or register by email.',
  };
  const showCredentials = !forgot && !resetting && !resend && (!verifying || needsLogin);
  const title = titles[mode] || 'Welcome back';
  return <div className="public-auth">
    <header className="public-header"><Brand/><a href="#">Back to Cohertia</a></header>
    <main id="main" className="auth-panel">
      <h1>{title}</h1>
      {register && <p>Start with an email address or an account you already use.</p>}
      {needsLogin && <p>Sign in with the account you created to confirm this verification link.</p>}
      {verifying && account && <p>Confirm the link for {account.email}.</p>}
      <Notice error={denied ? errors[mode] : undefined}/>
      {showCredentials && !verifying && (providers.data?.google || providers.data?.github) && <div className="provider-actions">
        {providers.data.google && <a className="button secondary" href="/api/auth/oauth/google/start">Continue with Google</a>}
        {providers.data.github && <a className="button secondary" href="/api/auth/oauth/github/start"><Github size={18}/> Continue with GitHub</a>}
      </div>}
      {showCredentials && !verifying && providers.data && !providers.data.google && !providers.data.github && <p className="muted">Google and GitHub sign-in are unavailable on this instance.</p>}
      <Form key={route + Boolean(account)} button={needsLogin ? 'Sign in to verify' : verifying ? 'Confirm email' : register ? 'Send verification email' : forgot ? 'Send reset link' : resend ? 'Send new link' : resetting ? 'Update password' : 'Sign in'}
        success={register ? 'If verification is needed, check your inbox for the link and sign in to confirm it.' : forgot ? 'If this address belongs to a verified account, check your inbox for a reset link.' : resend ? 'If verification is pending, check your inbox for a new link.' : resetting ? 'Password updated. You can sign in now.' : undefined}
        submit={async fields => {
          const password = String(fields.get('password') ?? '');
          const email = String(fields.get('email') ?? '');
          if (verifying && account) {
            await request('/auth/verify','POST',{token});
            await reload();
            go('home');
          } else if (resetting) {
            await request('/auth/reset','POST',{token,password});
          } else if (register) {
            await request('/auth/register','POST',{email,password});
          } else if (forgot || resend) {
            await request('/auth/' + mode,'POST',{email});
          } else {
            await request('/auth/login','POST',{email,password});
            await reload();
            if (!verifying) go('home');
          }
        }}>
        {(!verifying || needsLogin) && !resetting && <Field name="email" label="Email address" type="email" required autoComplete="email"/>}
        {(showCredentials || resetting) && <div className="field"><label htmlFor="auth-password">{resetting ? 'New password' : 'Password'}</label>
          <input id="auth-password" name="password" type="password" required maxLength={128} minLength={register || resetting ? 12 : 1}
            autoComplete={register || resetting ? 'new-password' : 'current-password'} aria-describedby={register || resetting ? 'password-hint' : undefined}/>
          {(register || resetting) && <small id="password-hint">Use at least 12 characters.</small>}</div>}
      </Form>
      <div className="auth-links">{register ? <a href="#login">Already have an account? Sign in</a> : <a href="#register">Create an account</a>}
        {forgot || resetting || resend ? <a href="#login">Return to sign in</a> : <a href="#forgot">Forgot your password?</a>}
        {!register && !forgot && !resend && !resetting && <a href="#resend">Request another verification link</a>}
        {resetting && <a href="#forgot">Request a new reset link</a>}
        {verifying && account && <button className="text-button" onClick={async () => { await request('/auth/logout','POST'); await reload(); }}>Use a different account</button>}
      </div>
    </main>
  </div>;
}
