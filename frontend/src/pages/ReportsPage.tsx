import { useEffect, useState } from 'react';
import {
  Box, Typography, Card, CardContent, Table, TableBody, TableCell,
  TableHead, TableRow, TableContainer, Button, TextField, MenuItem, CircularProgress, Alert,
} from '@mui/material';
import Download from '@mui/icons-material/Download';
import Add from '@mui/icons-material/Add';
import client from '../api/client';
import type { PaginatedResponse } from '../types';
import SubscriptionSelect from '../components/SubscriptionSelect';
import { useAuth } from '../context/AuthContext';

interface Report {
  id: string;
  title: string;
  report_type: string;
  format: string;
  generated_at: string;
}

export default function ReportsPage() {
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [subscriptionId, setSubscriptionId] = useState('');
  const [format, setFormat] = useState('pdf');
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState('');
  const { user } = useAuth();

  const fetchReports = async () => {
    const selected = localStorage.getItem('cco.subscription');
    setLoading(true);
    setReports([]);
    setError('');
    try {
      const res = await client.get<PaginatedResponse<Report>>('/reports');
      if (localStorage.getItem('cco.subscription') === selected) setReports(res.data.data);
    } catch {
      if (localStorage.getItem('cco.subscription') === selected) setError('Could not load the report list.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchReports();
    const refresh = () => { setSubscriptionId(localStorage.getItem('cco.subscription') || ''); void fetchReports(); };
    setSubscriptionId(localStorage.getItem('cco.subscription') || '');
    window.addEventListener('cco:subscription', refresh);
    return () => window.removeEventListener('cco:subscription', refresh);
  }, []);

  const generate = async () => {
    if (!subscriptionId) return;
    const selected = subscriptionId;
    setGenerating(true);
    setError('');
    try {
      await client.post('/reports/generate', { subscription_id: subscriptionId, report_type: 'monthly', format });
      if (localStorage.getItem('cco.subscription') === selected) await fetchReports();
    } catch {
      setError('Could not generate the report.');
    } finally {
      setGenerating(false);
    }
  };

  const download = async (report: Report) => {
    setError('');
    try {
      const { data } = await client.get<Blob>(`/reports/${report.id}/download`, { responseType: 'blob' });
      const url = URL.createObjectURL(data);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${report.title}.${report.format === 'excel' ? 'xlsx' : report.format}`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      setError('Could not download the report.');
    }
  };

  if (loading) return <Box display="flex" justifyContent="center" py={8}><CircularProgress /></Box>;

  return (
    <Box>
      <Typography variant="overline" color="primary.main" fontWeight={700}>EXPORTS</Typography>
      <Typography variant="h4" fontWeight={700} gutterBottom>Reports</Typography>
      <Typography color="text.secondary" mb={3}>Generate and download reports from stored subscription data.</Typography>

      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {user?.role !== 'viewer' && <Card sx={{ mb: 3 }}>
        <CardContent>
          <Box display="flex" gap={2} flexWrap="wrap" alignItems="center">
            <SubscriptionSelect value={subscriptionId} onChange={setSubscriptionId} />
            <TextField select label="Format" value={format} onChange={(e) => setFormat(e.target.value)} size="small" sx={{ minWidth: 120 }}>
              <MenuItem value="pdf">PDF</MenuItem>
              <MenuItem value="excel">Excel</MenuItem>
              <MenuItem value="csv">CSV</MenuItem>
            </TextField>
            <Button variant="contained" startIcon={<Add />} onClick={generate} disabled={!subscriptionId || generating}>
              Generate Report
            </Button>
          </Box>
        </CardContent>
      </Card>}

      <Card>
        <CardContent>
          <TableContainer sx={{ overflowX: 'auto' }}><Table size="small" sx={{ minWidth: 640 }}>
            <TableHead>
              <TableRow>
                <TableCell>Title</TableCell>
                <TableCell>Type</TableCell>
                <TableCell>Format</TableCell>
                <TableCell>Generated</TableCell>
                <TableCell>Action</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {reports.map((r) => (
                <TableRow key={r.id}>
                  <TableCell>{r.title}</TableCell>
                  <TableCell>{r.report_type}</TableCell>
                  <TableCell>{r.format.toUpperCase()}</TableCell>
                  <TableCell>{new Date(r.generated_at).toLocaleString()}</TableCell>
                  <TableCell>
                    <Button size="small" startIcon={<Download />} onClick={() => download(r)}>Download</Button>
                  </TableCell>
                </TableRow>
              ))}
              {reports.length === 0 && (
                <TableRow><TableCell colSpan={5} align="center" sx={{ py: 4 }}>No reports generated yet.</TableCell></TableRow>
              )}
            </TableBody>
          </Table></TableContainer>
        </CardContent>
      </Card>
    </Box>
  );
}
