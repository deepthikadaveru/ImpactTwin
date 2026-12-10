import { useState } from 'react';
import { api, apiUrl } from './api';
import { projectUrl } from './studioTypes';

type Plan = {
  status: 'blocked' | 'ready_for_offline_review';
  router_count: number; link_count: number; expected_adjacencies?: number;
  blockers: string[]; limits: string[];
};

export default function StudioLabPlan({ id, revision, dirty }: { id: string; revision: number; dirty: boolean }) {
  const [plan, setPlan] = useState<Plan>();
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const url = projectUrl(id) + '/lab-plan?revision=' + revision;
  const check = async () => {
    setPending(true); setError('');
    try {
      setPlan(await api<Plan>(url));
    } catch (err) {
      setPlan(undefined);
      setError(err instanceof Error ? err.message : 'Lab preparation check failed.');
    } finally {
      setPending(false);
    }
  };
  return <details className="workspace-card studio-lab">
    <summary>Prepare for lab validation</summary>
    <p>Check saved version {revision} for a small, isolated OSPF lab. This prepares configuration files for offline review.</p>
    {dirty && <p>Save a new version to include your current proposal in the bundle.</p>}
    <button className="control" disabled={pending} onClick={() => void check()}>{pending ? 'Checking saved version…' : 'Check saved version'}</button>
    {error && <p role="alert">{error}</p>}
    {plan && <div className="studio-lab-result" aria-live="polite">
      <strong>{plan.status === 'blocked' ? 'Configuration needs changes' : 'Bundle ready for offline review'}</strong>
      <p>{plan.router_count} routers · {plan.link_count} connections{plan.expected_adjacencies !== undefined ?
        ' · ' + plan.expected_adjacencies + ' expected directed OSPF neighbor entries' : ''}</p>
      {plan.blockers.length > 0 && <ul>{plan.blockers.map((blocker) => <li key={blocker}>{blocker}</li>)}</ul>}
      {plan.limits.length > 0 && <ul>{plan.limits.map((limit) => <li key={limit}>{limit}</li>)}</ul>}
      {plan.status === 'ready_for_offline_review' && <>
        <p>Deployment, convergence and restoration must be verified in the isolated lab before running interventions.</p>
        <a className="control" href={apiUrl(url + '&download=true')}>Download lab bundle</a>
      </>}
    </div>}
  </details>;
}
