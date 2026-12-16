import { useEffect, useState } from 'react';
import client from '../api/client';
import type { Subscription } from '../types';
import { Outlet, useNavigate, useLocation } from 'react-router-dom';
import {
  Alert, AppBar, Box, Drawer, IconButton, List, ListItemButton, ListItemIcon,
  ListItemText, Toolbar, Typography, Avatar, Menu, MenuItem, Divider,
} from '@mui/material';
import MenuIcon from '@mui/icons-material/Menu';
import Dashboard from '@mui/icons-material/Dashboard';
import DeleteSweep from '@mui/icons-material/DeleteSweep';
import Lightbulb from '@mui/icons-material/Lightbulb';
import TrendingUp from '@mui/icons-material/TrendingUp';
import Notifications from '@mui/icons-material/Notifications';
import Assessment from '@mui/icons-material/Assessment';
import Logout from '@mui/icons-material/Logout';
import Cloud from '@mui/icons-material/Cloud';
import Insights from '@mui/icons-material/Insights';
import AccountTree from '@mui/icons-material/AccountTree';
import { useAuth } from '../context/AuthContext';

const DRAWER_WIDTH = 260;

const navItems = [
  { label: 'Dashboard', path: '/', icon: <Dashboard /> },
  { label: 'Waste Detection', path: '/waste', icon: <DeleteSweep /> },
  { label: 'Recommendations', path: '/recommendations', icon: <Lightbulb /> },
  { label: 'Forecasting', path: '/forecast', icon: <TrendingUp /> },
  { label: 'Cost Intelligence', path: '/intelligence', icon: <Insights /> },
  { label: 'Agent Control', path: '/agents', icon: <AccountTree /> },
  { label: 'Alerts', path: '/alerts', icon: <Notifications /> },
  { label: 'Reports', path: '/reports', icon: <Assessment /> },
];

export default function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [subscriptions, setSubscriptions] = useState<Subscription[]>([]);
  const [sourceError, setSourceError] = useState(false);
  useEffect(() => {
    client.get<Subscription[]>('/subscriptions')
      .then(({ data }) => setSubscriptions(data))
      .catch(() => setSourceError(true));
  }, []);
  const hasDemo = subscriptions.some((s) => s.data_source === 'demo');
  const hasAzure = subscriptions.some((s) => s.data_source === 'azure');

  const drawer = (
    <Box>
      <Toolbar sx={{ gap: 1 }}>
        <Cloud color="primary" />
        <Typography variant="h6" noWrap fontWeight={700}>Cost Optimizer</Typography>
      </Toolbar>
      <Divider />
      <List>
        {navItems.map((item) => (
          <ListItemButton
            key={item.path}
            selected={location.pathname === item.path}
            onClick={() => { navigate(item.path); setMobileOpen(false); }}
          >
            <ListItemIcon>{item.icon}</ListItemIcon>
            <ListItemText primary={item.label} />
          </ListItemButton>
        ))}
      </List>
    </Box>
  );

  return (
    <Box sx={{ display: 'flex' }}>
      <AppBar position="fixed" sx={{ zIndex: (t) => t.zIndex.drawer + 1 }}>
        <Toolbar>
          <IconButton aria-label="Open navigation" color="inherit" edge="start" onClick={() => setMobileOpen(!mobileOpen)} sx={{ mr: 2, display: { sm: 'none' } }}>
            <MenuIcon />
          </IconButton>
          <Typography variant="h6" noWrap sx={{ flexGrow: 1 }}>Azure Cloud Cost Optimization</Typography>
          <IconButton aria-label="Account menu" onClick={(e) => setAnchorEl(e.currentTarget)}>
            <Avatar sx={{ width: 32, height: 32, bgcolor: 'secondary.main', fontSize: 14 }}>
              {user?.full_name?.charAt(0) || 'U'}
            </Avatar>
          </IconButton>
          <Menu anchorEl={anchorEl} open={Boolean(anchorEl)} onClose={() => setAnchorEl(null)}>
            <MenuItem disabled>
              <Typography variant="body2">{user?.email}</Typography>
            </MenuItem>
            <MenuItem disabled>
              <Typography variant="caption" color="text.secondary">Role: {user?.role}</Typography>
            </MenuItem>
            <Divider />
            <MenuItem onClick={() => { logout(); navigate('/login'); }}>
              <ListItemIcon><Logout fontSize="small" /></ListItemIcon>
              Logout
            </MenuItem>
          </Menu>
        </Toolbar>
      </AppBar>

      <Box component="nav" sx={{ width: { sm: DRAWER_WIDTH }, flexShrink: { sm: 0 } }}>
        <Drawer variant="temporary" open={mobileOpen} onClose={() => setMobileOpen(false)}
          sx={{ display: { xs: 'block', sm: 'none' }, '& .MuiDrawer-paper': { width: DRAWER_WIDTH } }}>
          {drawer}
        </Drawer>
        <Drawer variant="permanent" sx={{ display: { xs: 'none', sm: 'block' }, '& .MuiDrawer-paper': { width: DRAWER_WIDTH, boxSizing: 'border-box' } }} open>
          {drawer}
        </Drawer>
      </Box>

      <Box component="main" sx={{ flexGrow: 1, p: 3, width: { sm: `calc(100% - ${DRAWER_WIDTH}px)` }, mt: 8 }}>
        {sourceError && <Alert severity="warning" sx={{ mb: 2 }}>Subscription data sources could not be loaded.</Alert>}
        {hasDemo && <Alert severity="info" sx={{ mb: 2 }}>
          {hasAzure ? 'Workspace totals include simulated demo data and Azure subscription data.' : 'Demo data · This workspace includes simulated costs and resources.'}
        </Alert>}
        <Outlet context={subscriptions} />
      </Box>
    </Box>
  );
}
