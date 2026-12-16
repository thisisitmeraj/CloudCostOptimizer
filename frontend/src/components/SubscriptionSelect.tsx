import { useEffect } from 'react';
import { MenuItem, TextField } from '@mui/material';
import { useOutletContext } from 'react-router-dom';
import type { Subscription } from '../types';

export default function SubscriptionSelect({ value, onChange, disabled }: {
  value: string;
  onChange: (id: string) => void;
  disabled?: boolean;
}) {
  const subscriptions = useOutletContext<Subscription[]>();
  useEffect(() => {
    if (value || !subscriptions.length) return;
    const stored = localStorage.getItem('cco.subscription');
    onChange(subscriptions.find((item) => item.id === stored)?.id || subscriptions[0].id);
  }, [value, subscriptions, onChange]);
  useEffect(() => {
    const sync = () => {
      const stored = localStorage.getItem('cco.subscription');
      if (stored && stored !== value && subscriptions.some((item) => item.id === stored)) onChange(stored);
    };
    window.addEventListener('cco:subscription', sync);
    return () => window.removeEventListener('cco:subscription', sync);
  }, [value, subscriptions, onChange]);
  return (
    <TextField select label="Subscription" value={value} size="small"
      disabled={disabled || !subscriptions.length} sx={{ minWidth: 240 }}
      helperText={subscriptions.length ? undefined : 'No active subscriptions available.'}
      onChange={(event) => {
        localStorage.setItem('cco.subscription', event.target.value);
        onChange(event.target.value);
        window.dispatchEvent(new Event('cco:subscription'));
      }}>
      {subscriptions.map((sub) => (
        <MenuItem value={sub.id} key={sub.id}>
          {sub.display_name}{sub.data_source === 'demo' ? ' (simulated)' : ''}
        </MenuItem>
      ))}
    </TextField>
  );
}
