import { useEffect, useState } from 'react';
import {
  Box, Typography, Card, CardContent, Table, TableBody, TableCell,
  TableHead, TableRow, Chip, Grid, CircularProgress, Alert,
} from '@mui/material';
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
      try {
        const [recsRes, summaryRes] = await Promise.all([
          client.get<PaginatedResponse<Recommendation>>('/recommendations'),
          client.get('/recommendations/summary'),
        ]);
        setRecs(recsRes.data.data);
        setSummary(summaryRes.data);
      } catch {
        setFailed(true);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  if (loading) return <Box display="flex" justifyContent="center" py={8}><CircularProgress /></Box>;
  if (failed) return <Alert severity="error">Could not load recommendations.</Alert>;

  return (
    <Box>
      <Typography variant="h4" fontWeight={700} gutterBottom>Recommendations</Typography>
      <Typography color="text.secondary" mb={3}>Actionable cost optimization suggestions</Typography>

      <Grid container spacing={3} mb={3}>
        <Grid item xs={12} sm={4}>
          <StatCard title="Pending Recommendations" value={String(summary.total_recommendations)} />
        </Grid>
        <Grid item xs={12} sm={4}>
          <StatCard title="Monthly Savings" value={`$${Number(summary.total_monthly_savings).toLocaleString()}`} color="success.main" />
        </Grid>
        <Grid item xs={12} sm={4}>
          <StatCard title="Annual Savings" value={`$${Number(summary.total_annual_savings).toLocaleString()}`} color="secondary.main" />
        </Grid>
      </Grid>

      <Card>
        <CardContent>
          <Table>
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
                <TableRow><TableCell colSpan={7} align="center">No recommendations yet. Run a waste scan first.</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </Box>
  );
}
