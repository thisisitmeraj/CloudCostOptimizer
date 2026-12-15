import { useState } from 'react';
import { Alert, Box, Button, Card, CardContent, CircularProgress, Stack, Typography } from '@mui/material';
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

  const load = async () => {
    if (!subscriptionId) return;
    setLoading(true);
    setError('');
    try {
      const params = { subscription_id: subscriptionId };
      const [anomalyResult, attributionResult] = await Promise.all([
        client.get('/intelligence/anomalies', { params }),
        client.get('/intelligence/attribution', { params }),
      ]);
      setAnomalies(anomalyResult.data.anomalies);
      setContributors(attributionResult.data.contributors);
      setTotalChange(Number(attributionResult.data.total_change));
      setSource(anomalyResult.data.source);
    } catch {
      setError('Could not load cost intelligence.');
    } finally {
      setLoading(false);
    }
  };

  return <Box>
    <Typography variant="h4" fontWeight={700} gutterBottom>Cost Intelligence</Typography>
    <Stack direction="row" gap={2} mb={3}>
      <SubscriptionSelect value={subscriptionId} onChange={(id) => {
        setSubscriptionId(id);
        setAnomalies([]);
        setContributors([]);
        setSource('');
        setError('');
      }} disabled={loading} />
      <Button variant="contained" disabled={!subscriptionId || loading} onClick={load}>Analyze</Button>
    </Stack>
    {loading && <CircularProgress />}
    {error && <Alert severity="error">{error}</Alert>}
    {source && <Alert severity="info" sx={{ mb: 2 }}>Source: {source === 'demo' ? 'simulated demo costs' : 'stored Azure costs'}. Findings describe observed spending only.</Alert>}
    {source && <Stack gap={2}>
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
