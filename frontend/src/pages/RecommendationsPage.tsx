import { useEffect, useState } from 'react';
import {
  Box, Typography, Card, CardContent, Table, TableBody, TableCell,
  TableHead, TableRow, TableContainer, Chip, Grid, CircularProgress, Alert, Button, Stack,
} from '@mui/material';
import { Link as RouterLink } from 'react-router-dom';
import client from '../api/client';
import StatCard from '../components/StatCard';
import type { Recommendation, PaginatedResponse } from '../types';

export default function RecommendationsPage() {
  const [recs, setRecs] = useState<Recommendation[]>([]);
  const [summary, setSummary] = useState({ total_recommendations: 0, total_monthly_savings: 0, total_annual_savings: 0 });
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const fetchData = async () => {
      const selected = localStorage.getItem('cco.subscription');
      setLoading(true);
      setRecs([]);
      setSummary({ total_recommendations: 0, total_monthly_savings: 0, total_annual_savings: 0 });
      setFailed(false);
      try {
        const [recsRes, summaryRes] = await Promise.all([
          client.get<PaginatedResponse<Recommendation>>('/recommendations'),
          client.get('/recommendations/summary'),
        ]);
        if (localStorage.getItem('cco.subscription') === selected) { setRecs(recsRes.data.data); setSummary(summaryRes.data); }
      } catch {
        if (localStorage.getItem('cco.subscription') === selected) setFailed(true);
      } finally {
        setLoading(false);
      }
    };
    void fetchData();
    const refresh = () => { void fetchData(); };
    window.addEventListener('cco:subscription', refresh);
    return () => window.removeEventListener('cco:subscription', refresh);
  }, []);

  if (loading) return <Box display="flex" justifyContent="center" py={8}><CircularProgress /></Box>;
  if (failed) return <Alert severity="error">Could not load recommendations.</Alert>;

  return (
    <Box>
      <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }} gap={2} mb={3}>
        <Box><Typography variant="overline" color="primary.main" fontWeight={700}>OPTIMIZATION</Typography>
          <Typography variant="h4" fontWeight={700}>Recommendations</Typography>
          <Typography color="text.secondary">Review projected savings before proposing an action.</Typography></Box>
        <Button component={RouterLink} to="/intelligence" variant="outlined">Open read-only simulator</Button>
      </Stack>

      <Grid container spacing={3} mb={3}>
        <Grid item xs={12} sm={4}>
          <StatCard title="Pending Recommendations" value={String(summary.total_recommendations)} />
        </Grid>
        <Grid item xs={12} sm={4}>
          <StatCard title="Potential Monthly Savings" value={`$${Number(summary.total_monthly_savings).toLocaleString()}`} subtitle="Projected; not verified" color="success.main" />
        </Grid>
        <Grid item xs={12} sm={4}>
          <StatCard title="Potential Annual Savings" value={`$${Number(summary.total_annual_savings).toLocaleString()}`} subtitle="Projected; not verified" color="secondary.main" />
        </Grid>
      </Grid>

      <Card>
        <CardContent>
          <TableContainer sx={{ overflowX: 'auto' }}><Table size="small" sx={{ minWidth: 900 }}>
            <TableHead>
              <TableRow>
                <TableCell>Recommendation</TableCell>
                <TableCell>Type</TableCell>
                <TableCell align="right">Current Cost</TableCell>
                <TableCell align="right">Recommended</TableCell>
                <TableCell align="right">Monthly Savings</TableCell>
                <TableCell align="right">Annual Savings</TableCell>
                <TableCell>Status</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {recs.map((r) => (
                <TableRow key={r.id}>
                  <TableCell>
                    <Typography variant="body2" fontWeight={600}>{r.title}</Typography>
                    <Typography variant="caption" color="text.secondary">{r.description}</Typography>
                  </TableCell>
                  <TableCell><Chip label={r.recommendation_type.replace(/_/g, ' ')} size="small" /></TableCell>
                  <TableCell align="right">${Number(r.current_cost).toFixed(2)}</TableCell>
                  <TableCell align="right">${Number(r.recommended_cost).toFixed(2)}</TableCell>
                  <TableCell align="right" sx={{ color: 'success.main', fontWeight: 600 }}>${Number(r.monthly_savings).toFixed(2)}</TableCell>
                  <TableCell align="right">${Number(r.annual_savings).toFixed(2)}</TableCell>
                  <TableCell><Chip label={r.status} size="small" color={r.status === 'pending' ? 'warning' : 'default'} /></TableCell>
                </TableRow>
              ))}
              {recs.length === 0 && (
                <TableRow><TableCell colSpan={7} align="center" sx={{ py: 4 }}>No recommendations for this subscription yet.</TableCell></TableRow>
              )}
            </TableBody>
          </Table></TableContainer>
        </CardContent>
      </Card>
    </Box>
  );
}
