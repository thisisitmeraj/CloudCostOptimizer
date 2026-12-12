import { useEffect, useState } from 'react';
import { Alert, Grid, Typography, Card, CardContent, CircularProgress, Box } from '@mui/material';
import {
  PieChart, Pie, Cell, ResponsiveContainer, LineChart, Line,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, BarChart, Bar,
} from 'recharts';
import client from '../api/client';
import StatCard from '../components/StatCard';
import type { CostSummary, ServiceCost, ResourceGroupCost, DailyCostTrend, TopResource } from '../types';

const COLORS = ['#0078d4', '#107c10', '#ffb900', '#d13438', '#8764b8', '#00b7c3', '#498205'];

const formatCurrency = (v: number | string) => `$${Number(v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export default function DashboardPage() {
  const [loading, setLoading] = useState(true);
  const [summary, setSummary] = useState<CostSummary | null>(null);
  const [services, setServices] = useState<ServiceCost[]>([]);
  const [resourceGroups, setResourceGroups] = useState<ResourceGroupCost[]>([]);
  const [dailyTrend, setDailyTrend] = useState<DailyCostTrend[]>([]);
  const [topResources, setTopResources] = useState<TopResource[]>([]);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [summaryRes, servicesRes, rgRes, trendRes, topRes] = await Promise.all([
          client.get<CostSummary>('/costs/summary'),
          client.get<ServiceCost[]>('/costs/by-service'),
          client.get<ResourceGroupCost[]>('/costs/by-resource-group'),
          client.get<DailyCostTrend[]>('/costs/daily-trend'),
          client.get<TopResource[]>('/costs/top-resources?limit=10'),
        ]);
        setSummary(summaryRes.data);
        setServices(servicesRes.data.map((row) => ({ ...row, amount: Number(row.amount) })));
        setResourceGroups(rgRes.data.map((row) => ({ ...row, amount: Number(row.amount) })));
        setDailyTrend(trendRes.data.map((row) => ({ ...row, amount: Number(row.amount) })));
        setTopResources(topRes.data);
      } catch {
        setSummary(null);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  if (loading) {
    return <Box display="flex" justifyContent="center" py={8}><CircularProgress /></Box>;
  }
  if (!summary) return <Alert severity="error">Could not load cost analytics.</Alert>;

  return (
    <Box>
      <Typography variant="h4" fontWeight={700} gutterBottom>Cost Dashboard</Typography>
      <Typography color="text.secondary" mb={3}>Monitor and analyze your Azure cloud spending</Typography>

      <Grid container spacing={3} mb={3}>
        <Grid item xs={12} sm={6} md={3}>
          <StatCard title="Monthly Spend" value={formatCurrency(summary.total_monthly_spend)} growth={Number(summary.growth_percent)} />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <StatCard title="Previous Month" value={formatCurrency(summary?.previous_month_spend || 0)} color="text.primary" />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <StatCard title="Services" value={String(services.length)} subtitle="Active services" color="secondary.main" />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <StatCard title="Resource Groups" value={String(resourceGroups.length)} subtitle="Monitored groups" color="warning.main" />
        </Grid>
      </Grid>

      <Grid container spacing={3} mb={3}>
        <Grid item xs={12} md={8}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>Daily Cost Trend</Typography>
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={dailyTrend}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                  <YAxis tickFormatter={(v) => `$${v}`} />
                  <Tooltip formatter={(v: number) => formatCurrency(v)} />
                  <Legend />
                  <Line type="monotone" dataKey="amount" stroke="#0078d4" strokeWidth={2} dot={false} name="Daily Cost" />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} md={4}>
          <Card sx={{ height: '100%' }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>Spend by Service</Typography>
              <ResponsiveContainer width="100%" height={300}>
                <PieChart>
                  <Pie data={services.slice(0, 7)} dataKey="amount" nameKey="service_name" cx="50%" cy="50%" outerRadius={90} label={({ percentage }) => `${percentage}%`}>
                    {services.slice(0, 7).map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                  </Pie>
                  <Tooltip formatter={(v: number) => formatCurrency(v)} />
                </PieChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      <Grid container spacing={3}>
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>Spend by Resource Group</Typography>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={resourceGroups.slice(0, 8)} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis type="number" tickFormatter={(v) => `$${v}`} />
                  <YAxis type="category" dataKey="resource_group" width={120} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v: number) => formatCurrency(v)} />
                  <Bar dataKey="amount" fill="#107c10" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>Top Expensive Resources</Typography>
              <Box sx={{ maxHeight: 300, overflow: 'auto' }}>
                {topResources.map((r, i) => (
                  <Box key={i} display="flex" justifyContent="space-between" py={1.5} borderBottom="1px solid #eee">
                    <Box>
                      <Typography variant="body2" fontWeight={600}>{r.resource_name || 'Unknown'}</Typography>
                      <Typography variant="caption" color="text.secondary">{r.service_name} · {r.resource_group}</Typography>
                    </Box>
                    <Typography fontWeight={600}>{formatCurrency(r.amount)}</Typography>
                  </Box>
                ))}
                {topResources.length === 0 && <Typography color="text.secondary">No cost data available</Typography>}
              </Box>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
