import { useEffect, useState } from 'react';
import { Alert, Box, Card, CardContent, CircularProgress, Grid, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography } from '@mui/material';
import { ResponsiveContainer, AreaChart, Area, CartesianGrid, XAxis, YAxis, Tooltip } from 'recharts';
import client from '../api/client';
import SubscriptionSelect from '../components/SubscriptionSelect';
import type { DailyCostTrend, ServiceCost, ResourceGroupCost, CostSummary } from '../types';

const money = (value: number | string) => `$${Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;

export default function CostExplorerPage() {
  const [subscriptionId, setSubscriptionId] = useState('');
  const [summary, setSummary] = useState<CostSummary | null>(null);
  const [trend, setTrend] = useState<DailyCostTrend[]>([]);
  const [services, setServices] = useState<ServiceCost[]>([]);
  const [groups, setGroups] = useState<ResourceGroupCost[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    setSummary(null); setTrend([]); setServices([]); setGroups([]);
    if (!subscriptionId) return;
    let live = true;
    setLoading(true);
    setError('');
    const params = { subscription_id: subscriptionId };
    Promise.all([
      client.get<CostSummary>('/costs/summary', { params }),
      client.get<DailyCostTrend[]>('/costs/daily-trend', { params }),
      client.get<ServiceCost[]>('/costs/by-service', { params }),
      client.get<ResourceGroupCost[]>('/costs/by-resource-group', { params }),
    ]).then(([s, t, v, g]) => {
      if (!live) return;
      setSummary(s.data); setTrend(t.data); setServices(v.data); setGroups(g.data);
    }).catch(() => { if (live) setError('Cost data could not be loaded for this subscription.'); })
      .finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [subscriptionId]);

  return <Box>
    <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }} gap={2} mb={3}>
      <Box><Typography variant="h4">Cost Explorer</Typography><Typography color="text.secondary">Observed cost records by day, service and resource group</Typography></Box>
      <SubscriptionSelect value={subscriptionId} onChange={setSubscriptionId} />
    </Stack>
    {loading && <Box py={6} textAlign="center"><CircularProgress aria-label="Loading cost explorer" /></Box>}
    {error && <Alert severity="error">{error}</Alert>}
    {!loading && !error && summary && <>
      <Grid container spacing={2} mb={2}>
        <Grid item xs={12} sm={4}><Card><CardContent><Typography color="text.secondary">Current month</Typography><Typography variant="h5" fontWeight={700}>{money(summary.total_monthly_spend)}</Typography></CardContent></Card></Grid>
        <Grid item xs={12} sm={4}><Card><CardContent><Typography color="text.secondary">Equivalent prior period</Typography><Typography variant="h5" fontWeight={700}>{money(summary.previous_month_spend)}</Typography></CardContent></Card></Grid>
        <Grid item xs={12} sm={4}><Card><CardContent><Typography color="text.secondary">Change</Typography><Typography variant="h5" fontWeight={700}>{Number(summary.growth_percent).toFixed(1)}%</Typography></CardContent></Card></Grid>
      </Grid>
      <Card sx={{ mb: 2 }}><CardContent><Typography variant="h6" mb={2}>Daily expenditure</Typography>
        {trend.length ? <Box role="img" aria-label="Daily expenditure area chart" sx={{ width: '100%', height: 280 }}><ResponsiveContainer width="100%" height="100%"><AreaChart data={trend.map((row) => ({ date: row.date, amount: Number(row.amount) }))}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="date" tickFormatter={(v) => String(v).slice(5)} /><YAxis width={58} tickFormatter={(v) => `$${v}`} /><Tooltip formatter={(v: number) => money(v)} /><Area type="monotone" dataKey="amount" stroke="#4F46E5" fill="#4F46E528" strokeWidth={2} /></AreaChart></ResponsiveContainer></Box>
          : <Alert severity="info">No daily observations are available.</Alert>}
      </CardContent></Card>
      <Grid container spacing={2}>
        <Grid item xs={12} md={6}><Card><CardContent><Typography variant="h6" mb={1}>Services</Typography><TableContainer><Table size="small"><TableHead><TableRow><TableCell>Service</TableCell><TableCell align="right">Observed cost</TableCell></TableRow></TableHead><TableBody>{services.map((row) => <TableRow key={row.service_name}><TableCell>{row.service_name}</TableCell><TableCell align="right">{money(row.amount)}</TableCell></TableRow>)}{!services.length && <TableRow><TableCell colSpan={2}>No service costs</TableCell></TableRow>}</TableBody></Table></TableContainer></CardContent></Card></Grid>
        <Grid item xs={12} md={6}><Card><CardContent><Typography variant="h6" mb={1}>Resource groups</Typography><TableContainer><Table size="small"><TableHead><TableRow><TableCell>Group</TableCell><TableCell align="right">Observed cost</TableCell></TableRow></TableHead><TableBody>{groups.map((row) => <TableRow key={row.resource_group}><TableCell>{row.resource_group || 'Unassigned'}</TableCell><TableCell align="right">{money(row.amount)}</TableCell></TableRow>)}{!groups.length && <TableRow><TableCell colSpan={2}>No resource group costs</TableCell></TableRow>}</TableBody></Table></TableContainer></CardContent></Card></Grid>
      </Grid>
    </>}
    {!loading && !error && !summary && <Alert severity="info">Choose a subscription to explore costs.</Alert>}
  </Box>;
}
