export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'admin' | 'cloud_engineer' | 'viewer';
  is_active: boolean;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface CostSummary {
  total_monthly_spend: number;
  previous_month_spend: number;
  growth_percent: number;
  currency: string;
}

export interface ServiceCost {
  service_name: string;
  amount: number;
  percentage: number;
}

export interface ResourceGroupCost {
  resource_group: string;
  amount: number;
  percentage: number;
}

export interface DailyCostTrend {
  date: string;
  amount: number;
}

export interface TopResource {
  resource_id: string | null;
  resource_name: string | null;
  service_name: string;
  resource_group: string | null;
  amount: number;
}

export interface WasteFinding {
  id: string;
  resource_id: string;
  finding_type: string;
  severity: string;
  description: string;
  estimated_monthly_savings: number;
  status: string;
  detected_at: string;
}

export interface Recommendation {
  id: string;
  resource_id: string;
  recommendation_type: string;
  title: string;
  description: string;
  current_cost: number;
  recommended_cost: number;
  monthly_savings: number;
  annual_savings: number;
  confidence: number;
  status: string;
}

export interface Forecast {
  id: string;
  predicted_cost: number;
  lower_bound: number;
  upper_bound: number;
  confidence_level: number;
  period_start: string;
  period_end: string;
  model_used: string;
}

export interface Alert {
  id: string;
  alert_type: string;
  severity: string;
  title: string;
  message: string;
  is_acknowledged: boolean;
  triggered_at: string;
}

export interface PaginatedResponse<T> {
  data: T[];
  meta: { page: number; page_size: number; total: number };
}
