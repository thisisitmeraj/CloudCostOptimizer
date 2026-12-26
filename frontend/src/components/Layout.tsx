import { Suspense, useEffect, useState } from 'react';
import { Link as RouterLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  Alert, AppBar, Avatar, Box, Breadcrumbs, Chip, Divider, Drawer, IconButton, LinearProgress, Link,
  List, ListItemButton, ListItemIcon, ListItemText, Menu, MenuItem, Select,
  Stack, Toolbar, Tooltip, Typography, useMediaQuery, useTheme,
} from '@mui/material';
import DashboardRounded from '@mui/icons-material/DashboardRounded';
import ShowChartRounded from '@mui/icons-material/ShowChartRounded';
import SettingsRounded from '@mui/icons-material/SettingsRounded';
import StorageRounded from '@mui/icons-material/StorageRounded';
import AutoGraphRounded from '@mui/icons-material/AutoGraphRounded';
import TipsAndUpdatesRounded from '@mui/icons-material/TipsAndUpdatesRounded';
import AccountTreeRounded from '@mui/icons-material/AccountTreeRounded';
import NotificationsRounded from '@mui/icons-material/NotificationsRounded';
import DescriptionRounded from '@mui/icons-material/DescriptionRounded';
import MenuRounded from '@mui/icons-material/MenuRounded';
import ChevronLeftRounded from '@mui/icons-material/ChevronLeftRounded';
import ChevronRightRounded from '@mui/icons-material/ChevronRightRounded';
import DarkModeRounded from '@mui/icons-material/DarkModeRounded';
import LightModeRounded from '@mui/icons-material/LightModeRounded';
import LogoutRounded from '@mui/icons-material/LogoutRounded';
import CloudDoneRounded from '@mui/icons-material/CloudDoneRounded';
import CloudOffRounded from '@mui/icons-material/CloudOffRounded';
import client from '../api/client';
import type { Subscription } from '../types';
import { useAuth } from '../context/AuthContext';
import { useAppearance } from '../context/AppearanceContext';

const NAV = [
  { label: 'Overview', path: '/', icon: <DashboardRounded /> },
  { label: 'Cost Explorer', path: '/costs', icon: <ShowChartRounded /> },
  { label: 'Resources & waste', path: '/waste', icon: <StorageRounded /> },
  { label: 'Cost intelligence', path: '/intelligence', icon: <AutoGraphRounded /> },
  { label: 'Optimization', path: '/recommendations', icon: <TipsAndUpdatesRounded /> },
  { label: 'Forecasting', path: '/forecast', icon: <AutoGraphRounded /> },
  { label: 'Agent Control', path: '/agents', icon: <AccountTreeRounded /> },
  { label: 'Budgets & alerts', path: '/alerts', icon: <NotificationsRounded /> },
  { label: 'Reports', path: '/reports', icon: <DescriptionRounded /> },
  { label: 'Settings', path: '/settings', icon: <SettingsRounded /> },
];

export default function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('cco.sidebar') === 'collapsed');
  const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null);
  const [subscriptions, setSubscriptions] = useState<Subscription[]>([]);
  const [selectedId, setSelectedId] = useState(() => localStorage.getItem('cco.subscription') || '');
  const [connection, setConnection] = useState<'checking' | 'ready' | 'error'>('checking');
  const [sourceError, setSourceError] = useState(false);
  const { user, logout } = useAuth();
  const [logoutError, setLogoutError] = useState(false);
  const { mode, toggle } = useAppearance();
  const theme = useTheme();
  const mobile = useMediaQuery(theme.breakpoints.down('md'));
  const navigate = useNavigate();
  const location = useLocation();
  const width = collapsed ? 76 : 244;
  const active = subscriptions.find((item) => item.id === selectedId);
  const page = NAV.find((item) => item.path === location.pathname)?.label || 'Workspace';

  useEffect(() => {
    let live = true;
    Promise.allSettled([client.get<Subscription[]>('/subscriptions'), client.get('/health/ready')]).then(([list, health]) => {
      if (!live) return;
      if (list.status === 'fulfilled') {
        setSubscriptions(list.value.data);
        const stored = localStorage.getItem('cco.subscription');
        const next = list.value.data.find((item) => item.id === stored)?.id || list.value.data[0]?.id || '';
        setSelectedId(next);
        if (next && next !== stored) {
          localStorage.setItem('cco.subscription', next);
          window.dispatchEvent(new Event('cco:subscription'));
        }
      } else setSourceError(true);
      setConnection(health.status === 'fulfilled' && health.value.data?.database === 'connected' ? 'ready' : 'error');
    });
    return () => { live = false; };
  }, []);

  useEffect(() => {
    const sync = () => setSelectedId(localStorage.getItem('cco.subscription') || '');
    window.addEventListener('cco:subscription', sync);
    return () => window.removeEventListener('cco:subscription', sync);
  }, []);

  const chooseSubscription = (id: string) => {
    setSelectedId(id);
    localStorage.setItem('cco.subscription', id);
    window.dispatchEvent(new Event('cco:subscription'));
  };
  const toggleSidebar = () => setCollapsed((current) => {
    localStorage.setItem('cco.sidebar', current ? 'expanded' : 'collapsed');
    return !current;
  });

  const sidebar = <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
    <Stack direction="row" alignItems="center" justifyContent={collapsed ? 'center' : 'space-between'} sx={{ px: 2, minHeight: 72 }}>
      <Stack direction="row" alignItems="center" spacing={1.25} sx={{ minWidth: 0 }}>
        <Box sx={{ width: 34, height: 34, borderRadius: 2, bgcolor: 'primary.main', color: 'primary.contrastText', display: 'grid', placeItems: 'center', fontWeight: 800 }}>C</Box>
        {!collapsed && <Box sx={{ minWidth: 0 }}><Typography fontWeight={800} lineHeight={1.1}>CloudCost</Typography><Typography variant="caption" color="text.secondary">OPTIMIZER</Typography></Box>}
      </Stack>
      {!mobile && !collapsed && <IconButton aria-label="Collapse sidebar" onClick={toggleSidebar} size="small"><ChevronLeftRounded /></IconButton>}
    </Stack>
    <Divider />
    <List sx={{ px: 1.25, py: 2, flexGrow: 1 }} aria-label="Primary navigation">
      {NAV.map((item) => <Tooltip key={item.path} title={collapsed ? item.label : ''} placement="right">
        <ListItemButton component={RouterLink} to={item.path} selected={location.pathname === item.path}
          onClick={() => setMobileOpen(false)} aria-label={item.label}
          sx={{ minHeight: 43, mb: .5, borderRadius: 2, justifyContent: collapsed ? 'center' : 'initial',
            '&.Mui-selected': { bgcolor: 'action.selected', color: 'primary.main' } }}>
          <ListItemIcon sx={{ minWidth: collapsed ? 0 : 38, color: 'inherit' }}>{item.icon}</ListItemIcon>
          {!collapsed && <ListItemText primary={item.label} primaryTypographyProps={{ fontSize: 14, fontWeight: location.pathname === item.path ? 700 : 500 }} />}
        </ListItemButton>
      </Tooltip>)}
    </List>
    {!mobile && collapsed && <IconButton aria-label="Expand sidebar" onClick={toggleSidebar} sx={{ mx: 'auto', mb: 2 }}><ChevronRightRounded /></IconButton>}
    {!collapsed && <Box sx={{ px: 2, pb: 2 }}><Typography variant="caption" color="text.secondary">Deterministic offline analysis · Simulated execution only</Typography></Box>}
  </Box>;

  return <Box sx={{ display: 'flex', minHeight: '100vh' }}>
    <Link href="#main-content" sx={{ position: 'fixed', top: -80, left: 8, zIndex: 2000, bgcolor: 'background.paper', p: 1,
      '&:focus': { top: 8 } }}>Skip to content</Link>
    <Box component="nav" aria-label="Main navigation" sx={{ width: { md: width }, flexShrink: { md: 0 } }}>
      <Drawer variant="temporary" open={mobileOpen} onClose={() => setMobileOpen(false)} ModalProps={{ keepMounted: true }}
        sx={{ display: { xs: 'block', md: 'none' }, '& .MuiDrawer-paper': { width: 244 } }}>{sidebar}</Drawer>
      <Drawer variant="permanent" open sx={{ display: { xs: 'none', md: 'block' }, '& .MuiDrawer-paper': { width, overflowX: 'hidden', boxSizing: 'border-box', borderRight: 1, borderColor: 'divider' } }}>{sidebar}</Drawer>
    </Box>
    <Box sx={{ flexGrow: 1, minWidth: 0 }}>
      <AppBar position="sticky" color="inherit" elevation={0} sx={{ borderBottom: 1, borderColor: 'divider', bgcolor: 'background.paper' }}>
        <Toolbar sx={{ minHeight: 68, gap: 1.5 }}>
          {mobile && <IconButton aria-label="Open navigation" onClick={() => setMobileOpen(true)}><MenuRounded /></IconButton>}
          <Box sx={{ flexGrow: 1, minWidth: 0 }}><Breadcrumbs aria-label="Breadcrumb"><Link component={RouterLink} to="/" underline="hover" color="text.secondary">Workspace</Link><Typography color="text.primary" noWrap>{page}</Typography></Breadcrumbs></Box>
          <Select size="small" value={selectedId} onChange={(event) => chooseSubscription(event.target.value)} displayEmpty
            inputProps={{ 'aria-label': 'Active subscription' }} sx={{ minWidth: { xs: 116, sm: 180 }, maxWidth: 260, display: { xs: 'none', sm: 'inline-flex' } }}>
            {!subscriptions.length && <MenuItem value="" disabled>No subscriptions</MenuItem>}
            {subscriptions.map((item) => <MenuItem key={item.id} value={item.id}>{item.display_name}</MenuItem>)}
          </Select>
          <Tooltip title={connection === 'ready' ? 'API and database connected' : connection === 'checking' ? 'Checking connection' : 'Connection unavailable'}>
            <Chip size="small" icon={connection === 'ready' ? <CloudDoneRounded /> : <CloudOffRounded />}
              label={connection === 'ready' ? 'Connected' : connection === 'checking' ? 'Checking' : 'Offline'}
              color={connection === 'ready' ? 'success' : connection === 'checking' ? 'default' : 'error'} variant="outlined" sx={{ display: { xs: 'none', lg: 'inline-flex' } }} />
          </Tooltip>
          <Tooltip title={`Switch to ${mode === 'dark' ? 'light' : 'dark'} theme`}><IconButton aria-label={`Switch to ${mode === 'dark' ? 'light' : 'dark'} theme`} onClick={toggle}>{mode === 'dark' ? <LightModeRounded /> : <DarkModeRounded />}</IconButton></Tooltip>
          <IconButton aria-label="Account menu" onClick={(event) => setAnchorEl(event.currentTarget)}><Avatar sx={{ width: 34, height: 34, bgcolor: 'primary.main', fontSize: 14 }}>{user?.full_name?.charAt(0) || 'U'}</Avatar></IconButton>
          <Menu anchorEl={anchorEl} open={Boolean(anchorEl)} onClose={() => setAnchorEl(null)}>
            <MenuItem disabled>{user?.email}</MenuItem><MenuItem disabled>Role: {user?.role}</MenuItem><Divider />
            <MenuItem onClick={async () => {
              setAnchorEl(null);
              setLogoutError(false);
              try {
                await logout();
                navigate('/login');
              } catch {
                setLogoutError(true);
              }
            }}><LogoutRounded fontSize="small" sx={{ mr: 1 }} />Sign out</MenuItem>
          </Menu>
        </Toolbar>
      </AppBar>
      <Box component="main" id="main-content" sx={{ px: { xs: 2, sm: 3, xl: 4 }, py: { xs: 2, md: 3 }, maxWidth: 1680, mx: 'auto' }}>
        <Stack direction="row" gap={1} flexWrap="wrap" alignItems="center" sx={{ mb: 2, display: { sm: 'none' } }}>
          <Select size="small" value={selectedId} onChange={(event) => chooseSubscription(event.target.value)} displayEmpty inputProps={{ 'aria-label': 'Active subscription' }} sx={{ minWidth: 180 }}>
            {!subscriptions.length && <MenuItem value="" disabled>No subscriptions</MenuItem>}
            {subscriptions.map((item) => <MenuItem key={item.id} value={item.id}>{item.display_name}</MenuItem>)}
          </Select>
          <Chip size="small" label={connection === 'ready' ? 'Connected' : 'Connection unavailable'} color={connection === 'ready' ? 'success' : 'error'} variant="outlined" />
        </Stack>
        {logoutError && <Alert severity="error" sx={{ mb: 2 }}>Could not confirm sign out. Please try again.</Alert>}
        {sourceError && <Alert severity="warning" sx={{ mb: 2 }}>Subscriptions could not be loaded. Refresh to retry.</Alert>}
        {active && <Alert severity="info" sx={{ mb: 2 }} icon={false}>{active.data_source === 'demo' ? 'SIMULATED DEMO DATA' : 'STORED AZURE DATA'} · {active.display_name}{active.data_source === 'azure' ? ' · Live access is not verified' : ''}</Alert>}
        <Suspense fallback={<LinearProgress aria-label="Loading page" />}>
          <Outlet key={selectedId} context={subscriptions} />
        </Suspense>
      </Box>
    </Box>
  </Box>;
}
