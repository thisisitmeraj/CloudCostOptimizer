import { useEffect, useState } from 'react';
import {
  Box, Typography, Card, CardContent, Table, TableBody, TableCell,
  TableHead, TableRow, Chip, Button, CircularProgress, Grid,
} from '@mui/material';
import { PlayArrow } from '@mui/icons-material';
import client from '../api/client';
import StatCard from '../components/StatCard';
import type { WasteFinding, PaginatedResponse } from '../types';

const severityColor: Record<string, 'error' | 'warning' | 'info' | 'default'> = {
  critical: 'error', high: 'error', medium: 'warning', low: 'info',
};

export default function WastePage() {
  const [findings, setFindings] = useState<WasteFinding[]>([]);
  const [summary, setSummary] = useState({ total_findings: 0, total_monthly_savings: 0 });
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);

  const fetchData = async () => {
    try {
      const [findingsRes, summaryRes] = await Promise.all([
        client.get<PaginatedResponse<WasteFinding>>('/waste/findings'),
        client.get('/waste/summary'),
      ]);
      setFindings(findingsRes.data.data);
      setSummary(summaryRes.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const handleScan = async () => {
    setScanning(true);
    await client.post('/waste/scan');
    setTimeout(fetchData, 2000);
    setScanning(false);
  };

  if (loading) return <Box display="flex" justifyContent="center" py={8}><CircularProgress /></Box>;

  return (
    <Box>
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
        <Box>
          <Typography variant="h4" fontWeight={700}>Waste Detection</Typography>
          <Typography color="text.secondary">Identify idle and underutilized Azure resources</Typography>
        </Box>
        <Button variant="contained" startIcon={<PlayArrow />} onClick={handleScan} disabled={scanning}>
          {scanning ? 'Scanning...' : 'Run Scan'}
        </Button>
      </Box>

      <Grid container spacing={3} mb={3}>
        <Grid item xs={12} sm={6}>
          <StatCard title="Open Findings" value={String(summary.total_findings)} color="warning.main" />
        </Grid>
        <Grid item xs={12} sm={6}>
          <StatCard title="Potential Monthly Savings" value={`$${summary.total_monthly_savings.toLocaleString()}`} color="success.main" />
        </Grid>
      </Grid>

      <Card>
        <CardContent>
          <Table>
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
                  <TableCell align="right">${f.estimated_monthly_savings.toFixed(2)}</TableCell>
                  <TableCell>{f.status}</TableCell>
                </TableRow>
              ))}
              {findings.length === 0 && (
                <TableRow><TableCell colSpan={5} align="center">No waste findings. Run a scan to detect waste.</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </Box>
  );
}
