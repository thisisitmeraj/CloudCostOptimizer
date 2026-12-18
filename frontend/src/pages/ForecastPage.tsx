import { useEffect, useState } from 'react';
import { Alert, Box, Typography, Card, CardContent, Grid, CircularProgress, Button } from '@mui/material';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import client from '../api/client';
import StatCard from '../components/StatCard';
import type { Forecast } from '../types';
import SubscriptionSelect from '../components/SubscriptionSelect';
import { useAuth } from '../context/AuthContext';
import { isAxiosError } from 'axios';

type Evaluation = { model: string; mae: number; rmse: number; wape: number | null; folds: number };
type ForecastAnalysis = { source: string; evaluation: { model: string; evaluations: Evaluation[]; observed_days: number; missing_days: number } | null };

export default function ForecastPage() {
  const [subscriptionId, setSubscriptionId] = useState('');
  const [monthly, setMonthly] = useState<Forecast | null>(null);
  const [quarterly, setQuarterly] = useState<Forecast | null>(null);
  const [annual, setAnnual] = useState<Forecast | null>(null);
  const [analysis, setAnalysis] = useState<ForecastAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const { user } = useAuth();

  useEffect(() => {
    const sync = () => { setSubscriptionId(localStorage.getItem('cco.subscription') || ''); setMonthly(null); setQuarterly(null); setAnnual(null); setAnalysis(null); };
    sync();
    window.addEventListener('cco:subscription', sync);
    return () => window.removeEventListener('cco:subscription', sync);
  }, []);

  const fetchForecasts = async () => {
    if (!subscriptionId) return;
    setLoading(true);
    setError('');
    try {
      const [m, q, a, e] = await Promise.allSettled([
        client.get<Forecast>(`/forecast/monthly?subscription_id=${subscriptionId}`),
        client.get<Forecast>(`/forecast/quarterly?subscription_id=${subscriptionId}`),
        client.get<Forecast>(`/forecast/annual?subscription_id=${subscriptionId}`),
        client.get<ForecastAnalysis>(`/forecast/evaluation?subscription_id=${subscriptionId}`),
      ]);
      if (localStorage.getItem('cco.subscription') !== subscriptionId) return;
      setMonthly(m.status === 'fulfilled' ? m.value.data : null);
      setQuarterly(q.status === 'fulfilled' ? q.value.data : null);
      setAnnual(a.status === 'fulfilled' ? a.value.data : null);
      setAnalysis(e.status === 'fulfilled' ? e.value.data : null);
      if ([m, q, a, e].some((r) => r.status === 'rejected' && !(isAxiosError(r.reason) && r.reason.response?.status === 404))) {
        setError('Could not load all forecast periods.');
      } else if ([m, q, a].every((r) => r.status === 'rejected')) {
        setError('No forecasts are available for this subscription.');
      }
    } finally {
      setLoading(false);
    }
  };

  const generateForecasts = async () => {
    if (!subscriptionId) return;
    setLoading(true);
    try {
      await client.post('/forecast/generate', null, { params: { subscription_id: subscriptionId } });
      await fetchForecasts();
    } catch {
      setError('Could not generate forecasts.');
    } finally {
      setLoading(false);
    }
  };

  const chartData = [
    monthly && { period: 'Next Month', predicted: Number(monthly.predicted_cost), lower: Number(monthly.lower_bound), upper: Number(monthly.upper_bound) },
    quarterly && { period: 'Next Quarter', predicted: Number(quarterly.predicted_cost), lower: Number(quarterly.lower_bound), upper: Number(quarterly.upper_bound) },
    annual && { period: 'Annual', predicted: Number(annual.predicted_cost), lower: Number(annual.lower_bound), upper: Number(annual.upper_bound) },
  ].filter(Boolean) as { period: string; predicted: number; lower: number; upper: number }[];

  return (
    <Box>
      <Typography variant="overline" color="primary.main" fontWeight={700}>PREDICTION</Typography>
      <Typography variant="h4" fontWeight={700} gutterBottom>Cost forecasting</Typography>
      <Typography color="text.secondary" mb={3}>Historical cost estimates with model scores and an empirical interval.</Typography>

      <Box display="flex" gap={2} flexWrap="wrap" mb={3}>
        <SubscriptionSelect value={subscriptionId} disabled={loading} onChange={(id) => {
          setSubscriptionId(id);
          setMonthly(null);
          setQuarterly(null);
          setAnnual(null);
          setAnalysis(null);
          setError('');
        }} />
        <Button variant="contained" onClick={fetchForecasts} disabled={!subscriptionId || loading}>Load Forecasts</Button>
        {user?.role !== 'viewer' && <Button variant="outlined" onClick={generateForecasts} disabled={!subscriptionId || loading}>Regenerate</Button>}
      </Box>

      {error && <Alert severity="warning" sx={{ mb: 2 }}>{error}</Alert>}
      {analysis && !analysis.evaluation && <Alert severity="info" sx={{ mb: 2 }}>At least 28 observed days spanning 35 days are needed for model evaluation.</Alert>}
      {loading ? <Box py={5} textAlign="center"><CircularProgress aria-label="Loading forecasts" /></Box> : (
        <>
          <Grid container spacing={3} mb={3}>
            <Grid item xs={12} md={4}>
              <StatCard title="Next Month" value={monthly ? `$${Number(monthly.predicted_cost).toLocaleString()}` : 'N/A'} subtitle={monthly ? `${Number(monthly.lower_bound).toFixed(0)} – ${Number(monthly.upper_bound).toFixed(0)} empirical interval` : undefined} />
            </Grid>
            <Grid item xs={12} md={4}>
              <StatCard title="Next Quarter" value={quarterly ? `$${Number(quarterly.predicted_cost).toLocaleString()}` : 'N/A'} subtitle={quarterly ? `Model: ${quarterly.model_used}` : undefined} />
            </Grid>
            <Grid item xs={12} md={4}>
              <StatCard title="Annual Projection" value={annual ? `$${Number(annual.predicted_cost).toLocaleString()}` : 'N/A'} subtitle={annual ? 'Model estimate; interval calibration is unverified on live data' : undefined} />
            </Grid>
          {analysis?.evaluation && <Grid item xs={12}><Card><CardContent>
            <Typography variant="h6">Model evaluation</Typography>
            <Typography variant="body2">{analysis.source === 'demo' ? 'Simulated demo costs' : 'Stored Azure costs'} · Selected: {analysis.evaluation.model} · {analysis.evaluation.observed_days} observed days · {analysis.evaluation.missing_days} missing days</Typography>
            {analysis.evaluation.evaluations.map((item) => <Typography variant="body2" key={item.model}>
              {item.model}: MAE {item.mae.toFixed(2)}, RMSE {item.rmse.toFixed(2)}, WAPE {item.wape == null ? 'N/A' : `${item.wape.toFixed(1)}%`} ({item.folds} folds)
            </Typography>)}
            </CardContent></Card></Grid>}
          </Grid>

          {chartData.length > 0 && (
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>Forecast estimates and intervals</Typography>
                <ResponsiveContainer width="100%" height={300}>
                  <AreaChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="period" />
                    <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                    <Tooltip formatter={(v: number) => `$${v.toLocaleString()}`} />
                    <Area type="monotone" dataKey="upper" stackId="1" stroke="none" fill="#6258d926" name="Upper Bound" isAnimationActive={false} />
                    <Area type="monotone" dataKey="predicted" stackId="2" stroke="var(--finops-indigo, #6258d9)" fill="#6258d9" name="Predicted" isAnimationActive={false} />
                    <Area type="monotone" dataKey="lower" stackId="3" stroke="none" fill="#ffffff" name="Lower Bound" />
                  </AreaChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </Box>
  );
}
