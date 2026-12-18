import { useEffect, useState } from 'react';
import {
  Box, Typography, Card, CardContent, Table, TableBody, TableCell,
  TableHead, TableRow, TableContainer, Chip, Button, CircularProgress, Grid, Alert, Stack,
} from '@mui/material';
import PlayArrow from '@mui/icons-material/PlayArrow';
import client from '../api/client';
import StatCard from '../components/StatCard';
import type { WasteFinding, PaginatedResponse } from '../types';
import { useAuth } from '../context/AuthContext';

const severityColor: Record<string, 'error' | 'warning' | 'info' | 'default'> = {
  critical: 'error', high: 'error', medium: 'warning', low: 'info',
};

export default function WastePage() {
  const [findings, setFindings] = useState<WasteFinding[]>([]);
  const [summary, setSummary] = useState({ total_findings: 0, total_monthly_savings: 0 });
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const { user } = useAuth();

  const fetchData = async () => {
    const selected = localStorage.getItem('cco.subscription');
    setLoading(true);
    setFindings([]);
    setSummary({ total_findings: 0, total_monthly_savings: 0 });
    setNotice('');
    try {
      const [findingsRes, summaryRes] = await Promise.all([
        client.get<PaginatedResponse<WasteFinding>>('/waste/findings'),
        client.get('/waste/summary'),
      ]);
      if (localStorage.getItem('cco.subscription') === selected) { setFindings(findingsRes.data.data); setSummary(summaryRes.data); setError(''); }
    } catch {
      if (localStorage.getItem('cco.subscription') === selected) setError('Could not load waste findings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchData();
    const refresh = () => { void fetchData(); };
    window.addEventListener('cco:subscription', refresh);
    return () => window.removeEventListener('cco:subscription', refresh);
  }, []);

  const handleScan = async () => {
    const selected = localStorage.getItem('cco.subscription');
    setScanning(true);
    try {
      const { data } = await client.post('/waste/scan');
      if (localStorage.getItem('cco.subscription') === selected) { setNotice(data.message); await fetchData(); }
    } catch {
      setError('Could not start the waste scan.');
      setNotice('');
    } finally {
      setScanning(false);
    }
  };

  if (loading) return <Box display="flex" justifyContent="center" py={8}><CircularProgress /></Box>;

  return (
    <Box>
      <Stack direction={{ xs: 'column', sm: 'row' }} justifyContent="space-between" alignItems={{ sm: 'center' }} gap={2} mb={3}>
        <Box>
          <Typography variant="overline" color="primary.main" fontWeight={700}>RESOURCES</Typography>
          <Typography variant="h4" fontWeight={700}>Waste evidence</Typography>
          <Typography color="text.secondary">Review measured findings and evidence before taking action.</Typography>
        </Box>
        {user?.role !== 'viewer' && <Button variant="contained" startIcon={<PlayArrow />} onClick={handleScan} disabled={scanning}>
          {scanning ? 'Scanning...' : 'Run Scan'}
        </Button>}
      </Stack>

      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {notice && <Alert severity="info" sx={{ mb: 2 }} action={<Button onClick={fetchData}>Refresh</Button>}>{notice}</Alert>}
      <Grid container spacing={3} mb={3}>
        <Grid item xs={12} sm={6}>
          <StatCard title="Open Findings" value={String(summary.total_findings)} color="warning.main" />
        </Grid>
        <Grid item xs={12} sm={6}>
          <StatCard title="Potential Monthly Savings" value={`$${Number(summary.total_monthly_savings).toLocaleString()}`} subtitle="Estimate; not verified savings" color="success.main" />
        </Grid>
      </Grid>

      <Card>
        <CardContent>
          <TableContainer sx={{ overflowX: 'auto' }}><Table size="small" sx={{ minWidth: 720 }}>
            <TableHead>
              <TableRow>
                <TableCell>Type</TableCell>
                <TableCell>Description</TableCell>
                <TableCell>Severity</TableCell>
                <TableCell align="right">Est. Savings/mo</TableCell>
                <TableCell>Status</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {findings.map((f) => (
                <TableRow key={f.id}>
                  <TableCell><Chip label={f.finding_type.replace(/_/g, ' ')} size="small" /></TableCell>
                  <TableCell>{f.description}</TableCell>
                  <TableCell><Chip label={f.severity} color={severityColor[f.severity] || 'default'} size="small" /></TableCell>
                  <TableCell align="right">${Number(f.estimated_monthly_savings).toFixed(2)}</TableCell>
                  <TableCell>{f.status}</TableCell>
                </TableRow>
              ))}
              {findings.length === 0 && (
                <TableRow><TableCell colSpan={5} align="center" sx={{ py: 4 }}>No findings yet. Run a scan when inventory and utilization evidence are available.</TableCell></TableRow>
              )}
            </TableBody>
          </Table></TableContainer>
        </CardContent>
      </Card>
    </Box>
  );
}
