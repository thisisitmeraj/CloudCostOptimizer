import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box, Card, CardContent, TextField, Button, Typography, Alert, Tab, Tabs, Link,
} from '@mui/material';
import Cloud from '@mui/icons-material/Cloud';
import { useAuth } from '../context/AuthContext';

export default function LoginPage() {
  const [tab, setTab] = useState(0);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const { login, register } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (tab === 0) {
        await login(email, password);
      } else {
        await register(email, password, fullName);
      }
      navigate('/');
    } catch {
      setError(tab === 0 ? 'Invalid credentials' : 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Box minHeight="100vh" display="flex" alignItems="center" justifyContent="center" bgcolor="background.default">
      <Card sx={{ maxWidth: 420, width: '100%', mx: 2 }}>
        <CardContent sx={{ p: 4 }}>
          <Box textAlign="center" mb={3}>
            <Cloud sx={{ fontSize: 48, color: 'primary.main' }} />
            <Typography variant="h5" fontWeight={700} mt={1}>Cloud Cost Optimizer</Typography>
            <Typography color="text.secondary">Azure cost management platform</Typography>
          </Box>

          <Tabs value={tab} onChange={(_, v) => setTab(v)} centered sx={{ mb: 2 }}>
            <Tab label="Login" />
            <Tab label="Register" />
          </Tabs>

          {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

          <form onSubmit={handleSubmit}>
            {tab === 1 && (
              <TextField fullWidth label="Full Name" value={fullName} onChange={(e) => setFullName(e.target.value)} margin="normal" required />
            )}
            <TextField fullWidth label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} margin="normal" required />
            <TextField fullWidth label="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} margin="normal" required inputProps={tab === 1 ? { minLength: 8, maxLength: 128 } : undefined} helperText={tab === 1 ? 'Use at least 8 characters.' : undefined} />
            <Button fullWidth type="submit" variant="contained" size="large" disabled={loading} sx={{ mt: 2 }}>
              {tab === 0 ? 'Sign In' : 'Create Account'}
            </Button>
          </form>
          {import.meta.env.VITE_ENABLE_AZURE_AD === 'true' && (
            <Box textAlign="center" mt={2}>
              <Link href={`${import.meta.env.VITE_API_URL || '/api/v1'}/auth/azure/login`}>
                Sign in with Azure AD
              </Link>
            </Box>
          )}

        </CardContent>
      </Card>
    </Box>
  );
}
