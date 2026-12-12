type DecimalValue = string | number;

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

export interface Subscription {
  id: string;
  display_name: string;
  data_source: 'demo' | 'azure';
}

export interface CostSummary {
  total_monthly_spend: DecimalValue;
  previous_month_spend: DecimalValue;
  growth_percent: DecimalValue;
  currency: string;
}

export interface ServiceCost {
  service_name: string;
  amount: DecimalValue;
  percentage: DecimalValue;
}

export interface ResourceGroupCost {
  resource_group: string;
  amount: DecimalValue;
  percentage: DecimalValue;
}

export interface DailyCostTrend {
  date: string;
  amount: DecimalValue;
}

export interface TopResource {
  resource_id: string | null;
  resource_name: string | null;
  service_name: string;
  resource_group: string | null;
  amount: DecimalValue;
}

export interface WasteFinding {
  id: string;
  resource_id: string;
  finding_type: string;
  severity: string;
  description: string;
  estimated_monthly_savings: DecimalValue;
  status: string;
  detected_at: string;
}

export interface Recommendation {
  id: string;
  resource_id: string;
  recommendation_type: string;
  title: string;
  description: string;
  current_cost: DecimalValue;
  recommended_cost: DecimalValue;
  monthly_savings: DecimalValue;
  annual_savings: DecimalValue;
  confidence: DecimalValue;
  status: string;
}

export interface Forecast {
  id: string;
  predicted_cost: DecimalValue;
  lower_bound: DecimalValue;
  upper_bound: DecimalValue;
  confidence_level: DecimalValue;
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
