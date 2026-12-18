import { Alert, Box, Button, Card, CardContent, Chip, Stack, Typography } from '@mui/material';
import { useOutletContext } from 'react-router-dom';
import { useAppearance } from '../context/AppearanceContext';
import { useAuth } from '../context/AuthContext';
import SubscriptionSelect from '../components/SubscriptionSelect';
import type { Subscription } from '../types';

export default function SettingsPage() {
  const { mode, toggle } = useAppearance();
  const { user } = useAuth();
  const subscriptions = useOutletContext<Subscription[]>();
  const selectedId = localStorage.getItem('cco.subscription') || '';
  return <Box>
    <Typography variant="h4" gutterBottom>Settings</Typography>
    <Typography color="text.secondary" mb={3}>Workspace display and data context</Typography>
    <Stack gap={2} sx={{ maxWidth: 720 }}>
      <Card><CardContent><Typography variant="h6">Appearance</Typography>
        <Typography color="text.secondary" mb={2}>Current theme: {mode}. Your choice is saved on this device.</Typography>
        <Button variant="outlined" onClick={toggle}>Switch to {mode === 'dark' ? 'light' : 'dark'} theme</Button>
      </CardContent></Card>
      <Card><CardContent><Typography variant="h6">Subscriptions</Typography>
        <Box my={2}><SubscriptionSelect value={selectedId} onChange={(id) => { localStorage.setItem('cco.subscription', id); window.dispatchEvent(new Event('cco:subscription')); }} /></Box>
        {subscriptions.length ? subscriptions.map((item) => <Stack key={item.id} direction="row" alignItems="center" justifyContent="space-between" gap={2} py={.5}>
          <Typography>{item.display_name}</Typography><Chip size="small" variant="outlined" label={item.data_source === 'demo' ? 'Simulated demo' : 'Stored Azure data'} />
        </Stack>)
          : <Alert severity="info">No active subscriptions are available to this account.</Alert>}
      </CardContent></Card>
      <Card><CardContent><Typography variant="h6">Account</Typography><Typography color="text.secondary">{user?.email || 'Unavailable'} · {user?.role || 'Role unavailable'}</Typography></CardContent></Card>
      <Alert severity="info">Agent workflows use deterministic offline analysis. Approved executions are local simulations; they do not change Azure resources.</Alert>
    </Stack>
  </Box>;
}
