import { useEffect, useState } from 'react';
import {
  Box, Typography, Card, CardContent, Table, TableBody, TableCell,
  TableHead, TableRow, Chip, CircularProgress, Alert as ErrorAlert,
  Grid,
} from '@mui/material';
import client from '../api/client';
import type { Alert, PaginatedResponse } from '../types';
import { useAuth } from '../context/AuthContext';

const severityColor: Record<string, 'error' | 'warning' | 'info'> = {
  critical: 'error', warning: 'warning', info: 'info',
};

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectionKey, setSelectionKey] = useState(0);
  const [budgets, setBudgets] = useState<Array<{budget_id: string; name: string; amount: number; spent: number; status: string; predicted_breach_date: string | null}>>([]);
  const { user } = useAuth();

  useEffect(() => {
    const sync = () => setSelectionKey((value) => value + 1);
    window.addEventListener('cco:subscription', sync);
    return () => window.removeEventListener('cco:subscription', sync);
  }, []);

  useEffect(() => {
    const selected = localStorage.getItem('cco.subscription');
    setLoading(true);
    setError('');
    setAlerts([]);
    setBudgets([]);
    Promise.all([client.get<PaginatedResponse<Alert>>('/alerts'), client.get('/finops/budget-outlook')])
      .then(([res, outlook]) => { if (localStorage.getItem('cco.subscription') === selected) { setAlerts(res.data.data); setBudgets(outlook.data); } })
      .catch(() => { if (localStorage.getItem('cco.subscription') === selected) setError('Could not load alerts.'); })
      .finally(() => setLoading(false));
  }, [selectionKey]);

  const acknowledge = async (id: string) => {
    try {
      await client.patch(`/alerts/${id}/acknowledge`);
      setAlerts((prev) => prev.map((a) => a.id === id ? { ...a, is_acknowledged: true } : a));
      setError('');
    } catch {
      setError('Could not acknowledge the alert.');
    }
  };

  if (loading) return <Box display="flex" justifyContent="center" py={8}><CircularProgress /></Box>;

  return (
    <Box>
      <Typography variant="h4" fontWeight={700} gutterBottom>Alerts</Typography>
      <Typography color="text.secondary" mb={3}>Budget outlook and observed alerts for the selected subscription</Typography>

      {error && <ErrorAlert severity="error" sx={{ mb: 2 }}>{error}</ErrorAlert>}
      <Typography variant="h6" mb={1}>Budget outlook</Typography>
      <Grid container spacing={2} mb={3}>
        {budgets.map((item) => <Grid item xs={12} md={6} key={item.budget_id}><Card><CardContent>
          <Box display="flex" justifyContent="space-between" alignItems="center" gap={1} mb={1}>
            <Typography fontWeight={700}>{item.name}</Typography>
            <Chip size="small" label={item.status.replace(/_/g, ' ')} color={item.status.includes('breach') ? 'warning' : 'default'} />
          </Box>
          <Typography variant="body2" color="text.secondary">Observed {Number(item.spent).toLocaleString()} of {Number(item.amount).toLocaleString()} budget</Typography>
          {item.predicted_breach_date && <Typography variant="body2">Predicted breach: {item.predicted_breach_date}</Typography>}
        </CardContent></Card></Grid>)}
        {!budgets.length && <Grid item xs={12}><ErrorAlert severity="info">No budgets are configured for this subscription.</ErrorAlert></Grid>}
      </Grid>
      <Typography variant="h6" mb={1}>Recent alerts</Typography>
      <Card>
        <CardContent>
          <Table>
            <TableHead>
              <TableRow>
                <TableCell>Severity</TableCell>
                <TableCell>Title</TableCell>
                <TableCell>Message</TableCell>
                <TableCell>Triggered</TableCell>
                <TableCell>Status</TableCell>
                <TableCell>Action</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {alerts.map((a) => (
                <TableRow key={a.id}>
                  <TableCell><Chip label={a.severity} color={severityColor[a.severity] || 'default'} size="small" /></TableCell>
                  <TableCell><strong>{a.title}</strong></TableCell>
                  <TableCell>{a.message}</TableCell>
                  <TableCell>{new Date(a.triggered_at).toLocaleString()}</TableCell>
                  <TableCell>{a.is_acknowledged ? 'Acknowledged' : 'Active'}</TableCell>
                  <TableCell>
                    {!a.is_acknowledged && user?.role !== 'viewer' && (
                      <Chip label="Acknowledge" size="small" onClick={() => acknowledge(a.id)} clickable color="primary" />
                    )}
                  </TableCell>
                </TableRow>
              ))}
              {alerts.length === 0 && (
                <TableRow><TableCell colSpan={6} align="center">No alerts</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </Box>
  );
}
