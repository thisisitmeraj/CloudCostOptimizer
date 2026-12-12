import { Card, CardContent, Typography, Box } from '@mui/material';
import TrendingUp from '@mui/icons-material/TrendingUp';
import TrendingDown from '@mui/icons-material/TrendingDown';

interface StatCardProps {
  title: string;
  value: string;
  subtitle?: string;
  growth?: number;
  color?: string;
}

export default function StatCard({ title, value, subtitle, growth, color = 'primary.main' }: StatCardProps) {
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Typography color="text.secondary" variant="body2" gutterBottom>{title}</Typography>
        <Typography variant="h4" fontWeight={700} color={color}>{value}</Typography>
        {subtitle && <Typography variant="body2" color="text.secondary" mt={1}>{subtitle}</Typography>}
        {growth !== undefined && (
          <Box display="flex" alignItems="center" mt={1} color={growth >= 0 ? 'error.main' : 'success.main'}>
            {growth >= 0 ? <TrendingUp fontSize="small" /> : <TrendingDown fontSize="small" />}
            <Typography variant="body2" ml={0.5}>{Math.abs(growth).toFixed(1)}% vs last month</Typography>
          </Box>
        )}
      </CardContent>
    </Card>
  );
}
