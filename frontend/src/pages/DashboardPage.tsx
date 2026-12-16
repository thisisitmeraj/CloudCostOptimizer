import { useEffect, useState } from 'react';
import { Link as RouterLink, useOutletContext } from 'react-router-dom';
import { Alert, Box, Button, Card, CardContent, Chip, Grid, Skeleton, Stack, Typography } from '@mui/material';
import ArrowForwardRounded from '@mui/icons-material/ArrowForwardRounded';
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import client from '../api/client';
import SubscriptionSelect from '../components/SubscriptionSelect';
import type { CostSummary, DailyCostTrend, Forecast, Subscription } from '../types';

type Budget = { name: string; amount: number | string; spent: number | string; status: string };
type Anomalies = { anomalies: Array<{ day: string; severity: string; explanation: string }> };
type Attribution = { currency: string; contributors: Array<{ service_name: string; resource_id: string | null; change_amount: number | string }> };
type Workflow = { id: string; goal: string; status: string; created_at: string };
type Overview = { summary: CostSummary; trend: DailyCostTrend[]; forecast: Forecast | null; budgets: Budget[] | null; anomalies: Anomalies | null; attribution: Attribution | null; workflows: Workflow[] | null; savings: number | null };

const money = (value: number | string, currency = 'USD') => new Intl.NumberFormat(undefined, { style: 'currency', currency, maximumFractionDigits: 0 }).format(Number(value));
const empty = (message: string) => <Typography variant="body2" color="text.secondary">{message}</Typography>;

function Metric({ label, value, detail }: { label: string; value: string; detail: string }) {
  return <Card sx={{ height: '100%' }}><CardContent sx={{ p: 3 }}>
    <Typography variant="overline" color="text.secondary" fontWeight={700} letterSpacing="0.12em">{label}</Typography>
    <Typography variant="h4" fontWeight={750} letterSpacing="-0.035em" my={1}>{value}</Typography>
    <Typography variant="body2" color="text.secondary">{detail}</Typography>
  </CardContent></Card>;
}

function Heading({ title, href, action }: { title: string; href: string; action: string }) {
  return <Stack direction="row" justifyContent="space-between" alignItems="center" gap={1} mb={2}>
    <Typography variant="h6" fontWeight={700}>{title}</Typography>
    <Button component={RouterLink} to={href} size="small" endIcon={<ArrowForwardRounded fontSize="small" />}>{action}</Button>
  </Stack>;
}

export default function DashboardPage() {
  const subscriptions = useOutletContext<Subscription[]>();
  const [subscriptionId, setSubscriptionId] = useState('');
  const [data, setData] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!subscriptions.some((item) => item.id === subscriptionId)) {
      const saved = localStorage.getItem('cco.subscription');
      setSubscriptionId(subscriptions.find((item) => item.id === saved)?.id || subscriptions[0]?.id || '');
    }
  }, [subscriptions, subscriptionId]);

  useEffect(() => {
    const sync = () => setSubscriptionId(localStorage.getItem('cco.subscription') || '');
    window.addEventListener('cco:subscription', sync);
    return () => window.removeEventListener('cco:subscription', sync);
  }, []);

  useEffect(() => {
    if (!subscriptionId) { setData(null); return; }
    let cancelled = false;
    const load = async () => {
      setLoading(true); setError(''); setData(null);
      const params = { subscription_id: subscriptionId };
      const [summary, trend, forecast, budgets, anomalies, attribution, workflows, recommendations] = await Promise.allSettled([
        client.get<CostSummary>('/costs/summary', { params }),
        client.get<DailyCostTrend[]>('/costs/daily-trend', { params }),
        client.get<Forecast>('/forecast/monthly', { params }),
        client.get<Budget[]>('/finops/budget-outlook', { params }),
        client.get<Anomalies>('/intelligence/anomalies', { params }),
        client.get<Attribution>('/intelligence/attribution', { params }),
        client.get<Workflow[]>('/workflows', { params }),
        client.get<{ total_monthly_savings: number | string }>('/recommendations/summary', { params }),
      ]);
      if (cancelled) return;
      if (summary.status === 'rejected') { setError('Cost data could not be loaded for this subscription.'); setLoading(false); return; }
      setData({ summary: summary.value.data,
        trend: trend.status === 'fulfilled' ? trend.value.data.map((row) => ({ ...row, amount: Number(row.amount) })) : [],
        forecast: forecast.status === 'fulfilled' ? forecast.value.data : null,
        budgets: budgets.status === 'fulfilled' ? budgets.value.data : null,
        anomalies: anomalies.status === 'fulfilled' ? anomalies.value.data : null,
        attribution: attribution.status === 'fulfilled' ? attribution.value.data : null,
        workflows: workflows.status === 'fulfilled' ? workflows.value.data : null,
        savings: recommendations.status === 'fulfilled' ? Number(recommendations.value.data.total_monthly_savings) : null,
      });
      setLoading(false);
    };
    void load();
    return () => { cancelled = true; };
  }, [subscriptionId]);

  const currency = data?.summary.currency || 'USD';
  const budget = data?.budgets?.[0];
  const source = subscriptions.find((item) => item.id === subscriptionId)?.data_source;
  return <Box>
    <Stack direction={{ xs: 'column', sm: 'row' }} alignItems={{ sm: 'center' }} justifyContent="space-between" gap={2} mb={3}>
      <Box><Typography variant="overline" color="primary.main" fontWeight={700} letterSpacing="0.14em">FINOPS OVERVIEW</Typography>
        <Typography variant="h4" fontWeight={750} letterSpacing="-0.035em">Cloud cost command center</Typography>
        <Typography color="text.secondary">Stored cost evidence and local optimization activity.</Typography></Box>
      <SubscriptionSelect value={subscriptionId} onChange={(id) => { localStorage.setItem('cco.subscription', id); window.dispatchEvent(new Event('cco:subscription')); }} />
    </Stack>
    {source && <Chip size="small" sx={{ mb: 2 }} label={source === 'demo' ? 'Simulated demo subscription' : 'Stored Azure subscription'} color={source === 'demo' ? 'info' : 'primary'} />}
    {!subscriptionId && <Alert severity="info">Choose an active subscription to view its cost overview.</Alert>}
    {error && <Alert severity="error" sx={{ mb: 3 }}>{error}</Alert>}
    {loading && <Grid container spacing={2} aria-label="Loading cost overview">{Array.from({ length: 4 }, (_, i) => <Grid item xs={12} sm={6} lg={3} key={i}><Skeleton variant="rounded" height={150} /></Grid>)}</Grid>}
    {data && <>
      <Grid container spacing={2} mb={3}>
        <Grid item xs={12} sm={6} lg={3}><Metric label="Current month" value={money(data.summary.total_monthly_spend, currency)} detail={`${Math.abs(Number(data.summary.growth_percent)).toFixed(1)}% ${Number(data.summary.growth_percent) >= 0 ? 'above' : 'below'} equivalent prior period`} /></Grid>
        <Grid item xs={12} sm={6} lg={3}><Metric label="Next month forecast" value={data.forecast ? money(data.forecast.predicted_cost, currency) : 'Unavailable'} detail={data.forecast ? `${money(data.forecast.lower_bound, currency)}–${money(data.forecast.upper_bound, currency)} estimated interval` : 'Generate a forecast from observed history'} /></Grid>
        <Grid item xs={12} sm={6} lg={3}><Metric label="Potential savings" value={data.savings === null ? 'Unavailable' : money(data.savings, currency)} detail="Monthly projection; not verified savings" /></Grid>
        <Grid item xs={12} sm={6} lg={3}><Metric label="Budget outlook" value={budget ? budget.status.replace(/_/g, ' ') : 'No budget'} detail={budget ? `${budget.name}: ${money(budget.spent, currency)} of ${money(budget.amount, currency)}` : data.budgets === null ? 'Budget service unavailable' : 'Create a budget to monitor breaches'} /></Grid>
      </Grid>
      <Grid container spacing={2} mb={3}>
        <Grid item xs={12} lg={8}><Card sx={{ height: '100%' }}><CardContent sx={{ p: 3 }}><Heading title="Spending trend" href="/intelligence" action="Explore" />
          {data.trend.length ? <Box role="img" aria-label="Daily spending trend" sx={{ height: { xs: 240, md: 300 }, width: '100%' }}><ResponsiveContainer width="100%" height="100%"><AreaChart data={data.trend} margin={{ top: 8, right: 8, left: -10, bottom: 0 }}><CartesianGrid strokeDasharray="3 3" vertical={false} strokeOpacity={0.15} /><XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={28} /><YAxis tickFormatter={(v: number) => money(v, currency)} width={75} tick={{ fontSize: 11 }} /><Tooltip formatter={(v: number) => money(v, currency)} /><Area dataKey="amount" name="Daily cost" type="monotone" stroke="#4F46E5" fill="#4F46E5" fillOpacity={0.12} strokeWidth={2} dot={false} isAnimationActive={false} /></AreaChart></ResponsiveContainer></Box> : empty('No daily cost observations are available.')}
        </CardContent></Card></Grid>
        <Grid item xs={12} lg={4}><Card sx={{ height: '100%' }}><CardContent sx={{ p: 3 }}><Heading title="What changed" href="/intelligence" action="Attribution" />
          {data.attribution === null ? empty('Attribution is unavailable.') : data.attribution.contributors.length === 0 ? empty('No comparable cost records yet.') : data.attribution.contributors.slice(0, 5).map((item, i) => <Stack key={`${item.service_name}-${i}`} direction="row" justifyContent="space-between" gap={2} py={1.2} borderBottom="1px solid" borderColor="divider"><Box minWidth={0}><Typography variant="body2" fontWeight={650} noWrap>{item.service_name}</Typography><Typography variant="caption" color="text.secondary" noWrap>{item.resource_id || 'Unassigned resource'}</Typography></Box><Typography variant="body2" fontWeight={700} color={Number(item.change_amount) > 0 ? 'error.main' : 'success.main'}>{Number(item.change_amount) > 0 ? '+' : ''}{money(item.change_amount, data.attribution?.currency || currency)}</Typography></Stack>)}
        </CardContent></Card></Grid>
      </Grid>
      <Grid container spacing={2}>
        <Grid item xs={12} md={6}><Card sx={{ height: '100%' }}><CardContent sx={{ p: 3 }}><Heading title="Anomaly watch" href="/intelligence" action="Investigate" />
          {data.anomalies === null ? empty('Anomaly analysis is unavailable.') : data.anomalies.anomalies.length === 0 ? empty('No anomalies detected in the selected period.') : data.anomalies.anomalies.slice(0, 3).map((item) => <Box key={item.day} py={1}><Stack direction="row" justifyContent="space-between"><Typography variant="body2" fontWeight={650}>{item.day}</Typography><Chip size="small" label={item.severity} color={item.severity === 'critical' ? 'error' : 'warning'} /></Stack><Typography variant="body2" color="text.secondary">{item.explanation}</Typography></Box>)}
        </CardContent></Card></Grid>
        <Grid item xs={12} md={6}><Card sx={{ height: '100%' }}><CardContent sx={{ p: 3 }}><Heading title="Optimization activity" href="/agents" action="Agent Control" />
          {data.workflows === null ? empty('Workflow history is unavailable.') : data.workflows.length === 0 ? empty('No investigations yet. Start one in Agent Control.') : data.workflows.slice(0, 3).map((item) => <Stack key={item.id} direction="row" justifyContent="space-between" alignItems="center" gap={1} py={1.2} borderBottom="1px solid" borderColor="divider"><Box minWidth={0}><Typography variant="body2" fontWeight={650} noWrap>{item.goal.replace(/_/g, ' ')}</Typography><Typography variant="caption" color="text.secondary">{new Date(item.created_at).toLocaleDateString()}</Typography></Box><Chip size="small" variant="outlined" label={item.status.replace(/_/g, ' ')} /></Stack>)}
          <Typography variant="caption" color="text.secondary" display="block" mt={2}>Plans remain estimates until verified with observed costs.</Typography>
        </CardContent></Card></Grid>
      </Grid>
    </>}
  </Box>;
}
