import { lazy } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { CircularProgress, Box } from '@mui/material';
import { useAuth } from './context/AuthContext';
import Layout from './components/Layout';
import LoginPage from './pages/LoginPage';

const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const WastePage = lazy(() => import('./pages/WastePage'));
const RecommendationsPage = lazy(() => import('./pages/RecommendationsPage'));
const ForecastPage = lazy(() => import('./pages/ForecastPage'));
const AlertsPage = lazy(() => import('./pages/AlertsPage'));
const ReportsPage = lazy(() => import('./pages/ReportsPage'));
const IntelligencePage = lazy(() => import('./pages/IntelligencePage'));
const AgentControlPage = lazy(() => import('./pages/AgentControlPage'));
const CostExplorerPage = lazy(() => import('./pages/CostExplorerPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));

function PrivateRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <Box display="flex" justifyContent="center" alignItems="center" minHeight="100vh">
        <CircularProgress />
      </Box>
    );
  }
  return user ? <>{children}</> : <Navigate to="/login" />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <PrivateRoute>
            <Layout />
          </PrivateRoute>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="costs" element={<CostExplorerPage />} />
        <Route path="waste" element={<WastePage />} />
        <Route path="recommendations" element={<RecommendationsPage />} />
        <Route path="forecast" element={<ForecastPage />} />
        <Route path="alerts" element={<AlertsPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="intelligence" element={<IntelligencePage />} />
        <Route path="agents" element={<AgentControlPage />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}
