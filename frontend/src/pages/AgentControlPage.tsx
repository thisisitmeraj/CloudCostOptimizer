import { useState } from 'react';
import { Alert, Box, Button, Card, CardContent, CircularProgress, MenuItem, Stack, TextField, Typography } from '@mui/material';
import client from '../api/client';
import SubscriptionSelect from '../components/SubscriptionSelect';
import { useAuth } from '../context/AuthContext';

type Evidence = { source?: string; detail?: string; value?: string | number };
type AgentOutput = { agent?: string; status?: string; summary?: string; evidence?: Evidence[]; output_json?: { summary?: string; evidence?: Evidence[] } };
type Event = { agent?: string; event?: string; kind?: string; status?: string; created_at?: string; timestamp?: string; detail?: string; detail_json?: { summary?: string } };
type Goal = 'investigate_spending' | 'reduce_monthly_cost' | 'prevent_budget_breach' | 'low_risk_savings';
type PlanItem = { action?: string; resource_id?: string; expected?: number; risk?: string; explanation?: string };
type Approval = { id: string; decision?: string; plan_version?: number; consumed_at?: string | null };
type Workflow = {
  id: string; goal: string; status: string; plan_version?: number; source?: string;
  plan?: PlanItem[]; plan_json?: { proposals?: PlanItem[] } | PlanItem[];
  outputs?: AgentOutput[]; events?: Event[]; audit?: Event[]; approvals?: Approval[];
  checkpoints?: Array<{ stage?: string; status?: string; created_at?: string }>;
  error?: string | null; created_at?: string; updated_at?: string;
};
type WorkflowDetail = { run: Workflow; outputs: AgentOutput[]; events: Event[]; approvals: Approval[]; checkpoints?: Workflow['checkpoints'] };

const goals: Array<{value: Goal; label: string}> = [
  { value: 'investigate_spending', label: 'Investigate unexpected spending' },
  { value: 'reduce_monthly_cost', label: 'Reduce monthly cloud expenditure' },
  { value: 'prevent_budget_breach', label: 'Prevent a predicted budget breach' },
  { value: 'low_risk_savings', label: 'Identify low-risk savings opportunities' },
];

export default function AgentControlPage() {
  const { user } = useAuth();
  const [subscriptionId, setSubscriptionId] = useState('');
  const [goal, setGoal] = useState<Goal>(goals[0].value);
  const [runs, setRuns] = useState<Workflow[]>([]);
  const [run, setRun] = useState<Workflow | null>(null);
  const [revision, setRevision] = useState<Goal>(goals[0].value);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const refresh = async (selectedId?: string) => {
    if (!subscriptionId) return;
    setBusy(true);
    setError('');
    try {
      const { data } = await client.get<Workflow[]>('/workflows', { params: { subscription_id: subscriptionId } });
      setRuns(data);
      const id = selectedId || run?.id;
      if (id) {
        const detail = await client.get<WorkflowDetail>(`/workflows/${id}`, { params: { subscription_id: subscriptionId } });
        setRun({ ...detail.data.run, outputs: detail.data.outputs, events: detail.data.events,
          approvals: detail.data.approvals, checkpoints: detail.data.checkpoints });
      }
    } catch {
      setError('Could not load workflows.');
    } finally {
      setBusy(false);
    }
  };

  const submit = async () => {
    if (!subscriptionId || !goal) return;
    setBusy(true);
    setError('');
    try {
      const { data } = await client.post<Workflow>('/workflows', { subscription_id: subscriptionId, goal });
      setRun(data);
      await client.post(`/workflows/${data.id}/start`, null, { params: { subscription_id: subscriptionId } });
      await refresh(data.id);
      const list = await client.get<Workflow[]>('/workflows', { params: { subscription_id: subscriptionId } });
      setRuns(list.data);
    } catch {
      setError('Could not start the workflow.');
    } finally {
      setBusy(false);
    }
  };

  const decide = async (decision: 'approve' | 'reject' | 'revise') => {
    if (!run || !subscriptionId) return;
    setBusy(true);
    setError('');
    try {
      const body = decision === 'revise' ? { goal: revision }
        : decision === 'reject' ? { reason: 'Rejected by user' }
        : { plan_version: run.plan_version };
      await client.post(`/workflows/${run.id}/${decision}`, body, { params: { subscription_id: subscriptionId } });
      if (decision === 'revise') {
        await client.post(`/workflows/${run.id}/start`, null, { params: { subscription_id: subscriptionId } });
      }
      await refresh(run.id);
    } catch {
      setError(`Could not ${decision} this plan. Refresh to check its latest version.`);
      setBusy(false);
    }
  };

  const start = async () => {
    if (!run || !subscriptionId) return;
    setBusy(true);
    setError('');
    try {
      await client.post(`/workflows/${run.id}/start`, null, { params: { subscription_id: subscriptionId } });
      await refresh(run.id);
    } catch {
      setError('Could not start or recover the workflow.');
      setBusy(false);
    }
  };

  const execute = async () => {
    if (!run || !subscriptionId) return;
    const approval = run.approvals?.find((item) => item.decision === 'approved' && !item.consumed_at);
    if (!approval) return;
    setBusy(true);
    setError('');
    try {
      await client.post(`/workflows/${run.id}/execute`, { approval_id: approval.id }, { params: { subscription_id: subscriptionId } });
      await refresh(run.id);
    } catch {
      setError('Simulated execution failed or the approval is no longer valid. Refresh the workflow.');
      setBusy(false);
    }
  };

  const canDecide = run?.status === 'awaiting_approval' && user?.role !== 'viewer';
  const timeline = run?.events || run?.audit || [];
  const plan = run?.plan || (Array.isArray(run?.plan_json) ? run.plan_json : run?.plan_json?.proposals) || [];
  const canExecute = run?.status === 'approved' && run.approvals?.some((item) => item.decision === 'approved' && !item.consumed_at) && user?.role !== 'viewer';

  return <Box>
    <Typography variant="h4" fontWeight={700} gutterBottom>Agent Control Center</Typography>
    <Alert severity="info" sx={{ mb: 2 }}>Offline deterministic analysis. Approval permits a labelled simulation only; no Azure resource is changed. Estimates are not verified savings.</Alert>
    <Stack direction="row" gap={2} flexWrap="wrap" mb={2}>
      <SubscriptionSelect value={subscriptionId} disabled={busy} onChange={(id) => { setSubscriptionId(id); setRuns([]); setRun(null); setError(''); }} />
      <TextField select size="small" label="Goal" value={goal} onChange={(event) => setGoal(event.target.value as Goal)} sx={{ minWidth: 300 }}>
        {goals.map((item) => <MenuItem key={item.value} value={item.value}>{item.label}</MenuItem>)}
      </TextField>
      <Button variant="contained" onClick={submit} disabled={!subscriptionId || busy || user?.role === 'viewer'}>Start investigation</Button>
      <Button onClick={() => refresh()} disabled={!subscriptionId || busy}>Refresh</Button>
    </Stack>
    {busy && <CircularProgress size={22} />}
    {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
    <Stack gap={2}>
      <Card><CardContent>
        <Typography variant="h6">Workflow history</Typography>
        {runs.length === 0 && <Typography variant="body2">No workflows loaded for this subscription.</Typography>}
        {runs.map((item) => <Button key={item.id} onClick={() => refresh(item.id)} disabled={busy} sx={{ display: 'block', textAlign: 'left' }}>
          {item.goal} · {item.status} · {item.created_at || item.id}
        </Button>)}
      </CardContent></Card>
      {run && <>
        <Card><CardContent>
          <Typography variant="h6">{goals.find((item) => item.value === run.goal)?.label || run.goal}</Typography>
          <Typography>Status: {run.status} · Plan version: {run.plan_version ?? 'pending'} · Source: {run.source || 'stored subscription data'}</Typography>
          {run.error && <Alert severity="warning" sx={{ mt: 1 }}>{run.error}</Alert>}
          {run.status === 'interrupted' && <Typography variant="body2">This workflow was interrupted. Refresh to inspect recovery status.</Typography>}
          {['queued', 'interrupted', 'failed'].includes(run.status) && <Button onClick={start} disabled={busy}>Run or recover</Button>}
          {(run.checkpoints || []).map((item, index) => <Typography variant="body2" key={index}>Recovery checkpoint: {item.stage || 'workflow'} · {item.status || 'recorded'} · {item.created_at || ''}</Typography>)}
        </CardContent></Card>
        <Card><CardContent>
          <Typography variant="h6">Evidence and agent findings</Typography>
          {(run.outputs || []).length === 0 && <Typography variant="body2">Agent findings are pending.</Typography>}
          {(run.outputs || []).map((output, index) => <Box key={index} py={1}>
            <Typography fontWeight={600}>{output.agent || 'Specialist'} · {output.status || 'completed'}</Typography>
            {(output.summary || output.output_json?.summary) ?
              <Typography variant="body2">{output.summary || output.output_json?.summary}</Typography> :
              <Box component="pre" sx={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', fontSize: 12 }}>{JSON.stringify(output.output_json || {}, null, 2)}</Box>}
            {(Array.isArray(output.evidence || output.output_json?.evidence) ? (output.evidence || output.output_json?.evidence || []) : []).map((item, evidenceIndex) => <Typography variant="body2" key={evidenceIndex}>
              {item.source || 'Evidence'}: {item.detail || item.value || 'No detail supplied'}
            </Typography>)}
          </Box>)}
        </CardContent></Card>
        <Card><CardContent>
          <Typography variant="h6">Ranked optimization plan</Typography>
          {plan.length === 0 && <Typography variant="body2">No plan is available yet.</Typography>}
          {plan.map((item, index) => <Box key={index} py={1}>
            <Typography fontWeight={600}>{item.action || 'Action'} · {item.resource_id || 'No resource'} · expected ${Number(item.expected || 0).toFixed(2)}</Typography>
            <Typography variant="body2">Risk: {item.risk || 'not assessed'} · {item.explanation || 'No explanation supplied.'}</Typography>
          </Box>)}
          {canDecide && <Stack direction="row" gap={1} flexWrap="wrap" mt={2}>
            <Button variant="contained" color="success" onClick={() => decide('approve')} disabled={busy}>Approve simulated action</Button>
            <Button variant="outlined" color="error" onClick={() => decide('reject')} disabled={busy}>Reject</Button>
            <TextField select size="small" label="Revised goal" value={revision} onChange={(event) => setRevision(event.target.value as Goal)} sx={{ minWidth: 280 }}>
              {goals.map((item) => <MenuItem key={item.value} value={item.value}>{item.label}</MenuItem>)}
            </TextField>
            <Button onClick={() => decide('revise')} disabled={busy}>Request revision</Button>
          </Stack>}
          {canExecute && <Button variant="contained" sx={{ mt: 2 }} onClick={execute} disabled={busy}>Execute approved simulation</Button>}
        </CardContent></Card>
        <Card><CardContent>
          <Typography variant="h6">Activity and audit history</Typography>
          {timeline.length === 0 && <Typography variant="body2">No activity recorded yet.</Typography>}
          {timeline.map((item, index) => <Typography variant="body2" key={index}>
            {item.created_at || item.timestamp || 'Time pending'} · {item.agent || item.event || item.kind || 'Workflow'} · {item.status || item.detail || item.detail_json?.summary || ''}
          </Typography>)}
        </CardContent></Card>
      </>}
    </Stack>
  </Box>;
}
