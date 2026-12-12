import { MenuItem, TextField } from '@mui/material';
import { useOutletContext } from 'react-router-dom';
import type { Subscription } from '../types';

export default function SubscriptionSelect({ value, onChange, disabled }: {
  value: string;
  onChange: (id: string) => void;
  disabled?: boolean;
}) {
  const subscriptions = useOutletContext<Subscription[]>();
  return (
    <TextField select label="Subscription" value={value} size="small"
      disabled={disabled || !subscriptions.length} sx={{ minWidth: 240 }}
      helperText={subscriptions.length ? undefined : 'No active subscriptions available.'}
      onChange={(event) => onChange(event.target.value)}>
      {subscriptions.map((sub) => (
        <MenuItem value={sub.id} key={sub.id}>
          {sub.display_name}{sub.data_source === 'demo' ? ' (simulated)' : ''}
        </MenuItem>
      ))}
    </TextField>
  );
}
