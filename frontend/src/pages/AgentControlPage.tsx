import { useEffect, useRef, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import { Alert, Box, Button, Card, CardContent, Chip, CircularProgress, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle, Grid, MenuItem, Stack, TextField, Typography } from '@mui/material';
import client from '../api/client';
import SubscriptionSelect from '../components/SubscriptionSelect';
import { useAuth } from '../context/AuthContext';
import type { Subscription } from '../types';

type Evidence = { source?: string; detail?: string; value?: string | number };
type AgentOutput = { agent?: string; status?: string; summary?: string; evidence?: Evidence[]; output_json?: { summary?: string; evidence?: Evidence[] } };
type Event = { agent?: string; event?: string; kind?: string; status?: string; created_at?: string; timestamp?: string; detail?: string; detail_json?: { summary?: string } };
type Goal = 'investigate_spending' | 'reduce_monthly_cost' | 'prevent_budget_breach' | 'low_risk_savings';
type Reasoning = { mode?: 'deterministic' | 'llm_assisted' | 'fallback'; summary?: string; evidence_refs?: string[]; limitations?: string | string[]; token_usage?: { input_tokens: number; output_tokens: number } | null; latency_ms?: number; validation?: string };
type ProviderStatus = { configured?: boolean; available?: boolean; reasoning_mode?: string };
type PlanItem = { action?: string; resource_id?: string; expected?: number; risk?: string; explanation?: string };
type Approval = { id: string; decision?: string; plan_version?: number; consumed_at?: string | null };
type Workflow = {
  id: string; goal: string; status: string; plan_version?: number; source?: string;
  plan?: PlanItem[]; plan_json?: { proposals?: PlanItem[]; reasoning?: Reasoning } | PlanItem[];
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
  const subscriptions = useOutletContext<Subscription[]>();
  const [subscriptionId, setSubscriptionId] = useState('');
  const [goal, setGoal] = useState<Goal>(goals[0].value);
  const [goalText, setGoalText] = useState('');
  const [reasoningMode, setReasoningMode] = useState<'deterministic' | 'llm_assisted'>('deterministic');
  const [providerStatus, setProviderStatus] = useState<ProviderStatus | null>(null);
  const [runs, setRuns] = useState<Workflow[]>([]);
  const [run, setRun] = useState<Workflow | null>(null);
  const [revision, setRevision] = useState<Goal>(goals[0].value);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [confirm, setConfirm] = useState<'approve' | 'reject' | 'execute' | null>(null);
  const busyRef = useRef(false);
  useEffect(() => { if (subscriptionId) client.get<ProviderStatus>('/workflows/llm-status', { params: { subscription_id: subscriptionId } }).then(({ data }) => setProviderStatus(data)).catch(() => setProviderStatus({ available: false })); }, [subscriptionId]);
  useEffect(() => {
    if (!subscriptionId && subscriptions.length) {
      const saved = localStorage.getItem('cco.subscription');
      setSubscriptionId(subscriptions.find((item) => item.id === saved)?.id || subscriptions[0].id);
    }
  }, [subscriptionId, subscriptions]);
  useEffect(() => {
    if (!subscriptionId) return;
    let active = true;
    setBusy(true);
    client.get<Workflow[]>('/workflows', { params: { subscription_id: subscriptionId } })
      .then(({ data }) => { if (active) setRuns(data); })
      .catch(() => { if (active) setError('Could not load workflow history.'); })
      .finally(() => { if (active) setBusy(false); });
    return () => { active = false; };
  }, [subscriptionId]);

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
    if (!subscriptionId || (goalText.trim().length === 0 && !goal) || busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    setError('');
    try {
      const { data } = await client.post<Workflow>('/workflows', { subscription_id: subscriptionId,
        goal, goal_text: goalText.trim() || undefined, reasoning_mode: reasoningMode });
      setRun(data);
      await client.post(`/workflows/${data.id}/start`, null, { params: { subscription_id: subscriptionId } });
      await refresh(data.id);
      const list = await client.get<Workflow[]>('/workflows', { params: { subscription_id: subscriptionId } });
      setRuns(list.data);
    } catch {
      setError('Could not start the workflow.');
    } finally {
      setBusy(false);
      busyRef.current = false;
    }
  };

  const decide = async (decision: 'approve' | 'reject' | 'revise') => {
    if (!run || !subscriptionId || busyRef.current) return;
    busyRef.current = true;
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
    } finally {
      busyRef.current = false;
      setConfirm(null);
    }
  };

  const start = async () => {
    if (!run || !subscriptionId || busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    setError('');
    try {
      await client.post(`/workflows/${run.id}/start`, null, { params: { subscription_id: subscriptionId } });
      await refresh(run.id);
    } catch {
      setError('Could not start or recover the workflow.');
      setBusy(false);
    } finally {
      busyRef.current = false;
    }
  };

  const execute = async () => {
    if (!run || !subscriptionId || busyRef.current) return;
    const approval = run.approvals?.find((item) => item.decision === 'approved' && !item.consumed_at);
    if (!approval) return;
    busyRef.current = true;
    setBusy(true);
    setError('');
    try {
      await client.post(`/workflows/${run.id}/execute`, { approval_id: approval.id }, { params: { subscription_id: subscriptionId } });
      await refresh(run.id);
    } catch {
      setError('Simulated execution failed or the approval is no longer valid. Refresh the workflow.');
      setBusy(false);
    } finally {
      busyRef.current = false;
      setConfirm(null);
    }
  };

  const canEdit = user?.role === 'admin' || user?.role === 'cloud_engineer';
  const canDecide = run?.status === 'awaiting_approval' && canEdit;
  const timeline = run?.events || run?.audit || [];
  const plan = run?.plan || (Array.isArray(run?.plan_json) ? run.plan_json : run?.plan_json?.proposals) || [];
  const reasoning = run?.plan_json && !Array.isArray(run.plan_json) ? run.plan_json.reasoning : undefined;
  const canExecute = run?.status === 'approved' && run.approvals?.some((item) => item.decision === 'approved' && !item.consumed_at) && canEdit;

  return <Box sx={{ maxWidth: 1480, mx: 'auto', pb: 4 }}>
    <Typography variant="overline" color="secondary.main" fontWeight={700}>AI COMMAND CENTER</Typography>
    <Typography variant="h4" component="h1" fontWeight={750} gutterBottom>Agent Control</Typography>
    <Typography color="text.secondary" mb={2}>Investigate expenditure, inspect evidence, and review an optional local simulation.</Typography>
    <Alert severity="info" sx={{ mb: 3 }}>Financial calculations remain deterministic. LLM advice is optional and validated. Approved execution is a local simulation, never Azure remediation.</Alert>
    <Card sx={{ mb: 3 }}><CardContent><Typography variant="h6" mb={2}>Start an investigation</Typography><Stack direction={{ xs: 'column', md: 'row' }} gap={2} flexWrap="wrap" alignItems={{ md: 'center' }}>
      <SubscriptionSelect value={subscriptionId} disabled={busy} onChange={(id) => { setSubscriptionId(id); setRuns([]); setRun(null); setError(''); }} />
      <TextField select size="small" label="Goal" value={goal} onChange={(event) => setGoal(event.target.value as Goal)} sx={{ minWidth: 300 }}>
        {goals.map((item) => <MenuItem key={item.value} value={item.value}>{item.label}</MenuItem>)}
      </TextField>
      <TextField size="small" label="Describe your financial goal" value={goalText} onChange={(event) => setGoalText(event.target.value)} inputProps={{ maxLength: 500 }} helperText="Optional; leave blank to use the selected goal" sx={{ minWidth: { xs: 240, md: 360 }, flexGrow: 1 }} />
      <TextField select size="small" label="Reasoning mode" value={reasoningMode} onChange={(event) => setReasoningMode(event.target.value as 'deterministic' | 'llm_assisted')} sx={{ minWidth: 190 }}>
        <MenuItem value="deterministic">Deterministic offline</MenuItem>
        <MenuItem value="llm_assisted" disabled={!providerStatus?.available}>LLM assisted</MenuItem>
      </TextField>
      <Chip size="small" variant="outlined" label={providerStatus?.available ? 'LLM configured · connectivity unverified' : 'LLM provider unavailable'} />
      <Button variant="contained" onClick={submit} disabled={!subscriptionId || busy || !canEdit}>Run analysis</Button>
      <Button onClick={() => refresh()} disabled={!subscriptionId || busy}>Refresh</Button>
    </Stack></CardContent></Card>
    {busy && <CircularProgress size={22} />}
    {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
    <Grid container spacing={2.5}><Grid item xs={12} lg={4}><Card><CardContent>
        <Typography variant="h6">Workflow history</Typography>
        {runs.length === 0 && <Typography variant="body2" color="text.secondary">{subscriptionId ? 'No workflows for this subscription yet.' : 'Choose a subscription to view workflows.'}</Typography>}
        {runs.map((item) => <Button key={item.id} onClick={() => refresh(item.id)} disabled={busy} sx={{ display: 'block', textAlign: 'left' }}>
          {goals.find((goalItem) => goalItem.value === item.goal)?.label || item.goal}<br />{item.status.replace(/_/g, ' ')} · {item.created_at ? new Date(item.created_at).toLocaleString() : item.id}
        </Button>)}
      </CardContent></Card></Grid><Grid item xs={12} lg={8}><Stack gap={2.5}>
      {run && <>
        <Card><CardContent>
          <Typography variant="h6">{goals.find((item) => item.value === run.goal)?.label || run.goal}</Typography>
          <Stack direction="row" gap={1} flexWrap="wrap" my={1}><Chip size="small" color={run.status === 'failed' ? 'error' : run.status === 'awaiting_approval' ? 'warning' : 'info'} label={run.status.replace(/_/g, ' ')} /><Chip size="small" variant="outlined" label={`Plan v${run.plan_version ?? 'pending'}`} /><Chip size="small" variant="outlined" label={reasoning?.mode === 'llm_assisted' ? 'LLM assisted advice' : reasoning?.mode === 'fallback' ? 'Offline fallback' : 'Deterministic offline'} /></Stack>
          {reasoning && <Box sx={{ my: 2 }}><Chip size="small" color={reasoning.mode === 'llm_assisted' ? 'secondary' : 'default'} label={reasoning.mode === 'llm_assisted' ? reasoning.validation === 'partial' ? 'Partial LLM advice' : 'Validated LLM advice' : reasoning.mode === 'fallback' ? 'Deterministic fallback' : 'Deterministic reasoning'} />
            {reasoning.summary && <Typography variant="body2" mt={1}>{reasoning.summary}</Typography>}
            {!!reasoning.evidence_refs?.length && <Typography variant="body2" color="text.secondary">Evidence: {reasoning.evidence_refs.join(', ')}</Typography>}
            {reasoning.limitations && <Typography variant="body2" color="text.secondary">Limits: {Array.isArray(reasoning.limitations) ? reasoning.limitations.join('; ') : reasoning.limitations}</Typography>}
            {reasoning.validation && <Typography variant="caption" display="block">Validation: {reasoning.validation}</Typography>}
            {(reasoning.token_usage != null || reasoning.latency_ms != null) && <Typography variant="caption" display="block">{reasoning.token_usage ? `${reasoning.token_usage.input_tokens} input / ${reasoning.token_usage.output_tokens} output tokens reported` : 'Token usage unavailable'} · {reasoning.latency_ms != null ? `${reasoning.latency_ms} ms coordinator response` : 'Latency unavailable'}</Typography>}
          </Box>}
          {run.error && <Alert severity="warning" sx={{ mt: 1 }}>{run.error}</Alert>}
          {run.status === 'interrupted' && <Typography variant="body2">This workflow was interrupted. Refresh to inspect recovery status.</Typography>}
          {['queued', 'interrupted', 'failed', 'running'].includes(run.status) && <Button onClick={start} disabled={busy}>Run or recover</Button>}
          {(run.checkpoints || []).map((item, index) => <Typography variant="body2" color="text.secondary" key={index}>Recovery checkpoint: {item.stage || 'workflow'} · {item.created_at ? new Date(item.created_at).toLocaleString() : 'Time unavailable'}</Typography>)}
        </CardContent></Card>
        <Card><CardContent>
          <Typography variant="h6">Evidence and agent findings</Typography>
          {(run.outputs || []).length === 0 && <Typography variant="body2">Agent findings are pending.</Typography>}
          {(run.outputs || []).map((output, index) => <Box key={index} py={1.5} borderBottom={1} borderColor="divider">
            <Stack direction="row" justifyContent="space-between" gap={1}><Typography fontWeight={650}>{output.agent || 'Specialist'}</Typography><Chip size="small" label={output.status || 'completed'} /></Stack>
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
          {plan.map((item, index) => <Box key={index} p={2} my={1} border={1} borderColor="divider" borderRadius={2}>
            <Typography fontWeight={650}>{index + 1}. {item.action || 'Action'} · {item.resource_id || 'No resource'}</Typography>
            <Typography variant="body2">Expected monthly saving: {item.expected == null ? 'Unavailable' : Number(item.expected).toFixed(2)} (stored cost units) · Risk: {item.risk || 'not assessed'}</Typography>
            <Typography variant="body2" color="text.secondary">{item.explanation || 'No explanation supplied.'}</Typography>
          </Box>)}
          {canDecide && <Stack direction="row" gap={1} flexWrap="wrap" mt={2}>
            <Button variant="contained" onClick={() => setConfirm('approve')} disabled={busy || !plan.length}>Approve top action</Button>
            <Button variant="outlined" color="error" onClick={() => setConfirm('reject')} disabled={busy}>Reject</Button>
            <TextField select size="small" label="Revised goal" value={revision} onChange={(event) => setRevision(event.target.value as Goal)} sx={{ minWidth: 280 }}>
              {goals.map((item) => <MenuItem key={item.value} value={item.value}>{item.label}</MenuItem>)}
            </TextField>
            <Button onClick={() => decide('revise')} disabled={busy}>Request revision</Button>
          </Stack>}
          {canExecute && <Button variant="contained" sx={{ mt: 2 }} onClick={() => setConfirm('execute')} disabled={busy}>Run approved simulation</Button>}
        </CardContent></Card>
        <Card><CardContent>
          <Typography variant="h6">Activity and audit history</Typography>
          {timeline.length === 0 && <Typography variant="body2">No activity recorded yet.</Typography>}
          {timeline.map((item, index) => <Typography variant="body2" key={index} py={0.5} borderBottom={1} borderColor="divider">
            {item.created_at ? new Date(item.created_at).toLocaleString() : item.timestamp || 'Time pending'} · {item.agent || item.event || item.kind || 'Workflow'} · {item.status || item.detail || item.detail_json?.summary || ''}
          </Typography>)}
        </CardContent></Card>
      </>}
      {!run && <Card><CardContent sx={{ py: 7, textAlign: 'center' }}><Typography variant="h6">Select or start a workflow</Typography><Typography color="text.secondary">Evidence, plan decisions and audit history appear here.</Typography></CardContent></Card>}
    </Stack></Grid></Grid>
    <Dialog open={confirm !== null} onClose={() => !busy && setConfirm(null)} fullWidth maxWidth="sm" aria-labelledby="workflow-confirm-title">
      <DialogTitle id="workflow-confirm-title">{confirm === 'approve' ? 'Approve the top action?' : confirm === 'reject' ? 'Reject this plan?' : 'Run the approved simulation?'}</DialogTitle>
      <DialogContent><DialogContentText>{confirm === 'approve' ? 'Approval binds your account to this subscription, plan version and action for 15 minutes.' : confirm === 'reject' ? 'This decision is recorded in the audit history.' : 'This records a local simulation only. No Azure resource changes or verified savings result.'}</DialogContentText></DialogContent>
      <DialogActions><Button onClick={() => setConfirm(null)} disabled={busy}>Cancel</Button><Button variant="contained" color={confirm === 'reject' ? 'error' : 'primary'} disabled={busy} onClick={() => { if (confirm === 'execute') void execute(); else if (confirm) void decide(confirm); }}>Confirm</Button></DialogActions>
    </Dialog>
  </Box>;
}
