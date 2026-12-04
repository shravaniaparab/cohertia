import { FormEvent, ReactNode, useCallback, useEffect, useId, useRef, useState } from 'react';
import { AlertCircle, ArrowRight, Check, X } from 'lucide-react';
import { ApiError, request } from '../api';

export function Brand({ href = '#' }: { href?: string }) {
  return <a href={href} className="brand"><span className="brand-symbol" aria-hidden="true"><i/><i/><i/></span>Cohertia</a>;
}
export function PageTitle({ title, description, children }: { title: string; description?: string; children?: ReactNode }) {
  return <header className="page-title"><div><h1>{title}</h1>{description && <p>{description}</p>}</div>{children}</header>;
}
export function ActionLink({ to, children, secondary = false }: { to: string; children: ReactNode; secondary?: boolean }) {
  return <a className={'button' + (secondary ? ' secondary' : '')} href={'#' + to}>{children}<ArrowRight size={16} aria-hidden="true"/></a>;
}
export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return <section className="empty"><h2>{title}</h2>{children && <p>{children}</p>}{action}</section>;
}
export function Notice({ error, message }: { error?: string; message?: string }) {
  if (!error && !message) return null;
  return <div className={error ? 'notice error' : 'notice success'} role={error ? 'alert' : 'status'}>
    {error ? <AlertCircle size={18}/> : <Check size={18}/>}<span>{error || message}</span>
  </div>;
}
export function Skeleton() {
  return <div className="skeleton-group" role="status" aria-label="Loading"><i/><i/><i/></div>;
}

export function useResource<T>(path: string | null) {
  const [record, setRecord] = useState<{ path: string; data?: T; error?: string }>();
  const [revision, setRevision] = useState(0);
  const reload = useCallback(() => setRevision(value => value + 1), []);
  useEffect(() => {
    if (!path) return;
    let active = true;
    request<T>(path).then(data => {
      if (active) setRecord({ path, data });
    }).catch(error => {
      if (active) setRecord({ path, error: error.message });
    });
    return () => { active = false; };
  }, [path, revision]);
  return { data: record?.path === path ? record.data : undefined, error: record?.path === path ? record.error : undefined, reload };
}

export function Resource<T>({ resource, children }: { resource: ReturnType<typeof useResource<T>>; children: (value: T) => ReactNode }) {
  if (resource.error) return <><Notice error={resource.error}/><button className="secondary" onClick={resource.reload}>Try again</button></>;
  if (resource.data === undefined) return <Skeleton/>;
  return <>{children(resource.data)}</>;
}

export function useAction() {
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState<{ message?: string; error?: string }>({});
  const busy = useRef(false);
  async function run(fn: () => Promise<unknown>, message?: string) {
    if (busy.current) return;
    busy.current = true;
    setPending(true);
    setNotice({});
    try { await fn(); setNotice({message}); }
    catch (error) { setNotice({ error: error instanceof Error ? error.message : 'Please try again.' }); }
    finally { busy.current = false; setPending(false); }
  }
  return { pending, notice, run };
}

export function Form({ submit, children, button = 'Save changes', reset = false, success }: {
  submit: (fields: FormData) => Promise<unknown>; children: ReactNode; button?: string; reset?: boolean; success?: string;
}) {
  const action = useAction();
  function submitForm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const element = event.currentTarget;
    const fields = new FormData(element);
    void action.run(async () => {
      try {
        await submit(fields);
        if (reset) element.reset();
      } catch (error) {
        if (error instanceof ApiError) {
          for (const issue of error.fields) {
            const input = element.elements.namedItem(issue.field.split('.')[0]);
            if (input instanceof HTMLInputElement || input instanceof HTMLSelectElement || input instanceof HTMLTextAreaElement) {
              input.setCustomValidity(issue.message);
              input.addEventListener('input', () => input.setCustomValidity(''), {once:true});
              requestAnimationFrame(() => { input.focus(); input.reportValidity(); });
              break;
            }
          }
        }
        throw error;
      }
    }, success);
  }
  return <form className="stack form" onSubmit={submitForm}>
    <fieldset disabled={action.pending} className="stack">{children}<button className="button" type="submit">{action.pending ? 'Submitting…' : button}</button></fieldset>
    <Notice {...action.notice}/>
  </form>;
}

export function Field({ name, label, type = 'text', required, value, placeholder, max, min, step, autoComplete }: {
  name: string; label: string; type?: string; required?: boolean; value?: string | number;
  placeholder?: string; max?: number; min?: number; step?: string; autoComplete?: string;
}) {
  return <label className="field"><span>{label}</span><input name={name} type={type} required={required} defaultValue={value} placeholder={placeholder}
    maxLength={type === 'number' ? undefined : max ?? 160} max={type === 'number' ? max : undefined} min={min}
    step={step} autoComplete={autoComplete}/></label>;
}
export function Area({ name, label, value, required, max = 2000 }: { name: string; label: string; value?: string; required?: boolean; max?: number }) {
  return <label className="field"><span>{label}</span><textarea name={name} required={required} defaultValue={value} maxLength={max} rows={4}/></label>;
}
export function Select({ name, label, choices, value }: { name: string; label: string; choices: readonly (readonly [string,string])[]; value?: string | number }) {
  const id = useId();
  return <div className="field"><label htmlFor={id}>{label}</label><select id={id} name={name} defaultValue={value}>
    {choices.map(([key,text]) => <option key={key} value={key}>{text}</option>)}
  </select></div>;
}
export function TextRow({ title, subtitle, children }: { title: ReactNode; subtitle?: ReactNode; children?: ReactNode }) {
  return <article className="text-row"><div><h3>{title}</h3>{subtitle && <div className="muted">{subtitle}</div>}</div>{children}</article>;
}
export function Confirm({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { ref.current?.showModal(); }, []);
  return <dialog ref={ref} onCancel={onClose} aria-label={title}>
    <div className="dialog-head"><h2>{title}</h2><button onClick={onClose} type="button" className="icon-button" aria-label="Close dialog"><X size={20}/></button></div>
    {children}
  </dialog>;
}
export const str = (fields: FormData, key: string) => String(fields.get(key) ?? '').trim();
export const optional = (fields: FormData, key: string) => str(fields,key) || null;
