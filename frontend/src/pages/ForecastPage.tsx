import { useEffect, useState } from 'react';
import { Box, Typography, Card, CardContent, Grid, CircularProgress, TextField, Button } from '@mui/material';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import client from '../api/client';
import StatCard from '../components/StatCard';
import type { Forecast } from '../types';

export default function ForecastPage() {
  const [subscriptionId, setSubscriptionId] = useState('');
  const [monthly, setMonthly] = useState<Forecast | null>(null);
  const [quarterly, setQuarterly] = useState<Forecast | null>(null);
  const [annual, setAnnual] = useState<Forecast | null>(null);
  const [loading, setLoading] = useState(false);

  const fetchForecasts = async () => {
    if (!subscriptionId) return;
    setLoading(true);
    try {
      const [m, q, a] = await Promise.allSettled([
        client.get<Forecast>(`/forecast/monthly?subscription_id=${subscriptionId}`),
        client.get<Forecast>(`/forecast/quarterly?subscription_id=${subscriptionId}`),
        client.get<Forecast>(`/forecast/annual?subscription_id=${subscriptionId}`),
      ]);
      if (m.status === 'fulfilled') setMonthly(m.value.data);
      if (q.status === 'fulfilled') setQuarterly(q.value.data);
      if (a.status === 'fulfilled') setAnnual(a.value.data);
    } finally {
      setLoading(false);
    }
  };

  const generateForecasts = async () => {
    if (!subscriptionId) return;
    await client.post(`/forecast/generate?subscription_id=${subscriptionId}`);
    await fetchForecasts();
  };

  const chartData = [
    monthly && { period: 'Next Month', predicted: monthly.predicted_cost, lower: monthly.lower_bound, upper: monthly.upper_bound },
    quarterly && { period: 'Next Quarter', predicted: quarterly.predicted_cost, lower: quarterly.lower_bound, upper: quarterly.upper_bound },
    annual && { period: 'Annual', predicted: annual.predicted_cost, lower: annual.lower_bound, upper: annual.upper_bound },
  ].filter(Boolean) as { period: string; predicted: number; lower: number; upper: number }[];

  return (
    <Box>
      <Typography variant="h4" fontWeight={700} gutterBottom>Cost Forecasting</Typography>
      <Typography color="text.secondary" mb={3}>ML-powered cost predictions with confidence intervals</Typography>

      <Box display="flex" gap={2} mb={3}>
        <TextField label="Subscription ID" value={subscriptionId} onChange={(e) => setSubscriptionId(e.target.value)} size="small" sx={{ minWidth: 360 }} />
        <Button variant="contained" onClick={fetchForecasts} disabled={!subscriptionId || loading}>Load Forecasts</Button>
        <Button variant="outlined" onClick={generateForecasts} disabled={!subscriptionId}>Regenerate</Button>
      </Box>

      {loading ? <CircularProgress /> : (
        <>
          <Grid container spacing={3} mb={3}>
            <Grid item xs={12} md={4}>
              <StatCard title="Next Month" value={monthly ? `$${monthly.predicted_cost.toLocaleString()}` : 'N/A'} subtitle={monthly ? `${monthly.lower_bound.toFixed(0)} – ${monthly.upper_bound.toFixed(0)} (95% CI)` : undefined} />
            </Grid>
            <Grid item xs={12} md={4}>
              <StatCard title="Next Quarter" value={quarterly ? `$${quarterly.predicted_cost.toLocaleString()}` : 'N/A'} subtitle={quarterly ? `Model: ${quarterly.model_used}` : undefined} />
            </Grid>
            <Grid item xs={12} md={4}>
              <StatCard title="Annual Projection" value={annual ? `$${annual.predicted_cost.toLocaleString()}` : 'N/A'} subtitle={annual ? `${annual.confidence_level}% confidence` : undefined} />
            </Grid>
          </Grid>

          {chartData.length > 0 && (
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>Forecast with Confidence Intervals</Typography>
                <ResponsiveContainer width="100%" height={350}>
                  <AreaChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="period" />
                    <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                    <Tooltip formatter={(v: number) => `$${v.toLocaleString()}`} />
                    <Area type="monotone" dataKey="upper" stackId="1" stroke="none" fill="#0078d420" name="Upper Bound" />
                    <Area type="monotone" dataKey="predicted" stackId="2" stroke="#0078d4" fill="#0078d4" name="Predicted" />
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
