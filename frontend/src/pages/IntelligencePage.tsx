import { useEffect, useState } from 'react';
import { Alert, Box, Button, Card, CardContent, CircularProgress, MenuItem, Stack, TextField, Typography } from '@mui/material';
import client from '../api/client';
import SubscriptionSelect from '../components/SubscriptionSelect';

type Anomaly = {
  day: string;
  amount: number;
  expected: number;
  severity: string;
  explanation: string;
};

type Contributor = {
  service_name: string;
  resource_id: string | null;
  previous_amount: number;
  current_amount: number;
  change_amount: number;
  evidence: string;
};

export default function IntelligencePage() {
  const [subscriptionId, setSubscriptionId] = useState('');
  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
  const [contributors, setContributors] = useState<Contributor[]>([]);
  const [source, setSource] = useState('');
  const [totalChange, setTotalChange] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [budgets, setBudgets] = useState<Array<{name: string; status: string; predicted_breach_date: string | null}>>([]);
  const [waste, setWaste] = useState<Array<{resource_id: string; level: string; reasons: string[]}>>([]);
  const [resources, setResources] = useState<Array<{id: string; name: string; monthly_cost: number}>>([]);
  const [actions, setActions] = useState<Array<{id: string; scenario: string; status: string; projected_savings: number; observed_savings: number | null}>>([]);
  const [resourceId, setResourceId] = useState('');
  const [scenario, setScenario] = useState<'shutdown' | 'resize' | 'schedule' | 'remove'>('schedule');
  const [estimate, setEstimate] = useState<{conservative: number; expected: number; optimistic: number} | null>(null);

  useEffect(() => {
    const sync = () => { setSubscriptionId(localStorage.getItem('cco.subscription') || ''); setAnomalies([]); setContributors([]); setSource(''); setEstimate(null); setBudgets([]); setWaste([]); setResources([]); setActions([]); setResourceId(''); setTotalChange(0); setError(''); };
    sync();
    window.addEventListener('cco:subscription', sync);
    return () => window.removeEventListener('cco:subscription', sync);
  }, []);

  const load = async () => {
    if (!subscriptionId) return;
    setLoading(true);
    setError('');
    try {
      const params = { subscription_id: subscriptionId };
      const [anomalyResult, attributionResult, budgetResult, wasteResult, resourceResult, actionResult] = await Promise.all([
        client.get('/intelligence/anomalies', { params }),
        client.get('/intelligence/attribution', { params }),
        client.get('/finops/budget-outlook', { params }),
        client.get('/finops/waste-evidence', { params }),
        client.get('/finops/resources', { params }),
        client.get('/finops/actions', { params }),
      ]);
      if (localStorage.getItem('cco.subscription') !== subscriptionId) return;
      setAnomalies(anomalyResult.data.anomalies);
      setContributors(attributionResult.data.contributors);
      setTotalChange(Number(attributionResult.data.total_change));
      setSource(anomalyResult.data.source);
      setBudgets(budgetResult.data);
      setWaste(wasteResult.data);
      setResources(resourceResult.data);
      setActions(actionResult.data);
    } catch {
      if (localStorage.getItem('cco.subscription') === subscriptionId) setError('Could not load cost intelligence.');
    } finally {
      setLoading(false);
    }
  };

  const runSimulation = async () => {
    if (!resourceId) return;
    setError('');
    try {
      const result = await client.post('/finops/simulate', {
        subscription_id: subscriptionId, resource_id: resourceId, action: scenario,
        reduction_fraction: scenario === 'shutdown' || scenario === 'remove' ? 1 : 0.4,
        confidence: 0.7, operational_risk: 'medium', effort: 'medium',
      });
      if (localStorage.getItem('cco.subscription') === subscriptionId) setEstimate(result.data);
    } catch { setError('Could not calculate this scenario.'); }
  };

  return <Box>
    <Typography variant="h4" fontWeight={700} gutterBottom>Cost Intelligence</Typography>
    <Stack direction="row" gap={2} mb={3}>
      <SubscriptionSelect value={subscriptionId} onChange={(id) => {
        setSubscriptionId(id);
        setAnomalies([]);
        setContributors([]);
        setSource('');
        setEstimate(null);
        setError('');
      }} disabled={loading} />
      <Button variant="contained" disabled={!subscriptionId || loading} onClick={load}>Analyze</Button>
    </Stack>
    {loading && <CircularProgress />}
    {error && <Alert severity="error">{error}</Alert>}
    {source && <Alert severity="info" sx={{ mb: 2 }}>Source: {source === 'demo' ? 'simulated demo costs' : 'stored Azure costs'}. Findings describe observed spending only.</Alert>}
    {source && <Stack gap={2}>
      <Card><CardContent>
        <Typography variant="h6">Budget outlook</Typography>
        {budgets.length === 0 && <Typography>No budgets configured.</Typography>}
        {budgets.map((item) => <Typography key={item.name}>{item.name}: {item.status.replace(/_/g, ' ')}{item.predicted_breach_date ? ` · Expected breach ${item.predicted_breach_date}` : ''}</Typography>)}
      </CardContent></Card>
      <Card><CardContent>
        <Typography variant="h6">Waste evidence</Typography>
        {waste.length === 0 && <Typography>No inventory observations available.</Typography>}
        {waste.map((item) => <Typography key={item.resource_id}>{item.resource_id}: {item.level.replace(/_/g, ' ')} · {item.reasons.join('; ')}</Typography>)}
      </CardContent></Card>
      <Card><CardContent>
        <Typography variant="h6">Read-only cost scenario</Typography>
        <Stack direction="row" gap={2} my={2} flexWrap="wrap">
          <TextField select label="Resource" value={resourceId} onChange={(event) => setResourceId(event.target.value)} sx={{ minWidth: 220 }}>
            {resources.map((item) => <MenuItem key={item.id} value={item.id}>{item.name} · ${Number(item.monthly_cost).toFixed(2)}/month</MenuItem>)}
          </TextField>
          <TextField select label="Action" value={scenario} onChange={(event) => setScenario(event.target.value as typeof scenario)}>
            {(['shutdown', 'resize', 'schedule', 'remove'] as const).map((item) => <MenuItem key={item} value={item}>{item}</MenuItem>)}
          </TextField>
          <Button onClick={runSimulation} disabled={!resourceId}>Estimate</Button>
        </Stack>
        <Typography variant="body2">Assumptions: 40% cost reduction for resize/schedule, full reduction for shutdown/removal, 70% confidence, medium risk and effort. No resource changes occur.</Typography>
        {estimate && <Typography>Monthly savings: conservative ${Number(estimate.conservative).toFixed(2)} · expected ${Number(estimate.expected).toFixed(2)} · optimistic ${Number(estimate.optimistic).toFixed(2)}</Typography>}
      </CardContent></Card>
      <Card><CardContent>
        <Typography variant="h6">Optimization actions</Typography>
        {actions.length === 0 && <Typography>No actions proposed.</Typography>}
        {actions.map((item) => <Typography key={item.id}>{item.scenario} · {item.status} · projected ${Number(item.projected_savings).toFixed(2)} · observed {item.observed_savings == null ? 'unverified' : `$${Number(item.observed_savings).toFixed(2)}`}</Typography>)}
      </CardContent></Card>
      <Card><CardContent>
        <Typography variant="h6">Spending anomalies</Typography>
        {anomalies.length === 0 && <Typography>No anomalies found in the selected period.</Typography>}
        {anomalies.map((item) => <Box key={item.day} py={1}>
          <Typography fontWeight={600}>{item.day} · {item.severity} · ${Number(item.amount).toFixed(2)}</Typography>
          <Typography variant="body2">{item.explanation}</Typography>
        </Box>)}
      </CardContent></Card>
      <Card><CardContent>
        <Typography variant="h6">Change in observed costs · ${totalChange.toFixed(2)}</Typography>
        {contributors.length === 0 && <Typography>No cost records in the comparison period.</Typography>}
        {contributors.map((item, index) => <Box key={index} py={1}>
          <Typography fontWeight={600}>{item.service_name} · {item.resource_id || 'Unassigned resource'} · ${Number(item.change_amount).toFixed(2)}</Typography>
          <Typography variant="body2">Previous ${Number(item.previous_amount).toFixed(2)} · Current ${Number(item.current_amount).toFixed(2)} · Observed cost records</Typography>
        </Box>)}
      </CardContent></Card>
    </Stack>}
  </Box>;
}
