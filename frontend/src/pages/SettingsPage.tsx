import { Alert, Box, Button, Card, CardContent, Stack, Typography } from '@mui/material';
import { useOutletContext } from 'react-router-dom';
import { useAppearance } from '../context/AppearanceContext';
import type { Subscription } from '../types';

export default function SettingsPage() {
  const { mode, toggle } = useAppearance();
  const subscriptions = useOutletContext<Subscription[]>();
  return <Box>
    <Typography variant="h4" gutterBottom>Settings</Typography>
    <Typography color="text.secondary" mb={3}>Workspace display and data context</Typography>
    <Stack gap={2} sx={{ maxWidth: 720 }}>
      <Card><CardContent><Typography variant="h6">Appearance</Typography>
        <Typography color="text.secondary" mb={2}>Current theme: {mode}. Your choice is saved on this device.</Typography>
        <Button variant="outlined" onClick={toggle}>Switch to {mode === 'dark' ? 'light' : 'dark'} theme</Button>
      </CardContent></Card>
      <Card><CardContent><Typography variant="h6">Subscriptions</Typography>
        {subscriptions.length ? subscriptions.map((item) => <Typography key={item.id} py={.5}>{item.display_name} · {item.data_source === 'demo' ? 'Simulated demo data' : 'Stored Azure data'}</Typography>)
          : <Alert severity="info">No active subscriptions are available to this account.</Alert>}
      </CardContent></Card>
      <Alert severity="info">Agent workflows use deterministic offline analysis. Approved executions are local simulations; they do not change Azure resources.</Alert>
    </Stack>
  </Box>;
}
