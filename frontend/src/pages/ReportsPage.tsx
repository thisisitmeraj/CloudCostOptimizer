import { useEffect, useState } from 'react';
import {
  Box, Typography, Card, CardContent, Table, TableBody, TableCell,
  TableHead, TableRow, Button, TextField, MenuItem, CircularProgress,
} from '@mui/material';
import { Download, Add } from '@mui/icons-material';
import client from '../api/client';
import type { PaginatedResponse } from '../types';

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

  const fetchReports = async () => {
    const res = await client.get<PaginatedResponse<Report>>('/reports');
    setReports(res.data.data);
    setLoading(false);
  };

  useEffect(() => { fetchReports(); }, []);

  const generate = async () => {
    if (!subscriptionId) return;
    setGenerating(true);
    await client.post('/reports/generate', {
      subscription_id: subscriptionId,
      report_type: 'monthly',
      format,
    });
    await fetchReports();
    setGenerating(false);
  };

  const download = (id: string) => {
    window.open(`/api/v1/reports/${id}/download`, '_blank');
  };

  if (loading) return <Box display="flex" justifyContent="center" py={8}><CircularProgress /></Box>;

  return (
    <Box>
      <Typography variant="h4" fontWeight={700} gutterBottom>Reports</Typography>
      <Typography color="text.secondary" mb={3}>Generate and export cost reports</Typography>

      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Box display="flex" gap={2} alignItems="center">
            <TextField label="Subscription ID" value={subscriptionId} onChange={(e) => setSubscriptionId(e.target.value)} size="small" sx={{ minWidth: 300 }} />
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
      </Card>

      <Card>
        <CardContent>
          <Table>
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
                    <Button size="small" startIcon={<Download />} onClick={() => download(r.id)}>Download</Button>
                  </TableCell>
                </TableRow>
              ))}
              {reports.length === 0 && (
                <TableRow><TableCell colSpan={5} align="center">No reports generated yet</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </Box>
  );
}
