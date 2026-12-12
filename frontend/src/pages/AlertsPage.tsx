import { useEffect, useState } from 'react';
import {
  Box, Typography, Card, CardContent, Table, TableBody, TableCell,
  TableHead, TableRow, Chip, CircularProgress, Alert as ErrorAlert,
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
  const { user } = useAuth();

  useEffect(() => {
    client.get<PaginatedResponse<Alert>>('/alerts')
      .then((res) => setAlerts(res.data.data))
      .catch(() => setError('Could not load alerts.'))
      .finally(() => setLoading(false));
  }, []);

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
      <Typography color="text.secondary" mb={3}>Budget thresholds, cost spikes, and anomalies</Typography>

      {error && <ErrorAlert severity="error" sx={{ mb: 2 }}>{error}</ErrorAlert>}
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
