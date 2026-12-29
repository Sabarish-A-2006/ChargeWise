export type AlarmSoundType = "pulse_chime" | "horizon_bell" | "crisp_sonar" | "gentle_rise" | "custom";
export type DeviceType = "laptop" | "smartphone" | "tablet" | "wearable" | "other";
export type ConnectionStatus = "live" | "simulated" | "stale" | "never_seen";

export interface UserPreference {
  theme: "dark" | "light";
  default_target_percentage: number;
  almost_complete_threshold: number;
  reminder_interval_minutes: number;
  alert_completion: boolean;
  alert_almost_complete: boolean;
  alert_disconnected: boolean;
  alert_connection_lost: boolean;
  alert_unusual_behavior: boolean;
  alert_scheduled_reminder: boolean;
  in_app_enabled: boolean;
  browser_push_enabled: boolean;
  email_enabled: boolean;
  telegram_enabled: boolean;
  telegram_chat_id: string | null;
  alarm_enabled: boolean;
  desktop_alarm_enabled: boolean;
  alarm_sound: AlarmSoundType;
  alarm_volume: number;
  alarm_lead_minutes: number;
  custom_alarm_filename: string | null;
  custom_alarm_mime: string | null;
  custom_alarm_size_bytes: number | null;
  data_retention_days: number;
  share_anonymous_stats: boolean;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  timezone: string;
  last_login_at: string | null;
  created_at: string;
  preferences: UserPreference | null;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface HostBatteryInfo {
  available: boolean;
  model_name?: string | null;
  os_platform?: string | null;
  battery_percentage?: number | null;
  is_charging?: boolean | null;
  power_plugged?: boolean | null;
  fully_charged?: boolean | null;
  battery_condition?: string | null;
  battery_health_pct?: number | null;
  cycle_count?: number | null;
  design_capacity_mah?: number | null;
  full_charge_capacity_mah?: number | null;
  nominal_charge_capacity_mah?: number | null;
  current_capacity_mah?: number | null;
  voltage_mv?: number | null;
  amperage_ma?: number | null;
  power_watts?: number | null;
  temperature_c?: number | null;
  time_remaining_minutes?: number | null;
  recorded_at?: string | null;
  reason?: string | null;
}

export interface Device {
  id: string;
  name: string;
  device_type: DeviceType;
  os_platform: string | null;
  model_name: string | null;
  battery_capacity_wh: number | null;
  target_percentage: number;
  is_demo: boolean;
  is_local_host: boolean;
  monitoring_enabled: boolean;
  allow_temperature: boolean;
  allow_health_metrics: boolean;
  polling_interval_seconds: number;
  last_battery_percentage: number | null;
  last_is_charging: boolean | null;
  last_power_plugged: boolean | null;
  last_fully_charged: boolean | null;
  last_temperature_c: number | null;
  last_battery_health_pct: number | null;
  last_cycle_count: number | null;
  battery_chip: string | null;
  battery_condition: string | null;
  design_capacity_mah: number | null;
  full_charge_capacity_mah: number | null;
  nominal_charge_capacity_mah: number | null;
  current_capacity_mah: number | null;
  last_voltage_mv: number | null;
  last_amperage_ma: number | null;
  last_power_watts: number | null;
  last_time_remaining_minutes: number | null;
  last_charging_rate_pct_per_min: number | null;
  last_seen_at: string | null;
  last_data_source: string | null;
  agent_version: string | null;
  connection_status: ConnectionStatus;
  created_at: string;
  updated_at: string;
  latest_prediction_eta_minutes: number | null;
  latest_prediction_completion_at: string | null;
  latest_prediction_confidence: number | null;
  latest_prediction_state: string | null;
  latest_prediction_source: string | null;
}

export interface DeviceCreatedResponse {
  device: Device;
  api_key: string;
  key_prefix: string;
  note: string;
}

export interface DeviceCredential {
  id: string;
  key_prefix: string;
  label: string;
  is_active: boolean;
  last_used_at: string | null;
  created_at: string;
}

export interface PairingTokenResponse {
  pairing_token: string;
  expires_at: string;
  suggested_name: string | null;
  suggested_type: string;
  qr_payload: string;
}

export interface BatteryReading {
  id: string;
  device_id: string;
  session_id: string | null;
  battery_percentage: number;
  is_charging: boolean;
  power_plugged: boolean;
  temperature_c: number | null;
  battery_health_pct: number | null;
  cycle_count: number | null;
  charging_rate_pct_per_min: number | null;
  voltage_mv: number | null;
  amperage_ma: number | null;
  power_watts: number | null;
  time_remaining_minutes: number | null;
  data_source: string;
  recorded_at: string;
}

export interface ChargingSession {
  id: string;
  device_id: string;
  device_name: string | null;
  device_type: string | null;
  started_at: string;
  ended_at: string | null;
  reached_target_at: string | null;
  start_percentage: number;
  end_percentage: number | null;
  target_percentage: number;
  duration_minutes: number | null;
  plugged_after_target_minutes: number;
  avg_charging_rate_pct_per_min: number | null;
  peak_temperature_c: number | null;
  is_overnight: boolean;
  is_demo: boolean;
  status: string;
  readings_count: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface Prediction {
  id: string;
  device_id: string;
  session_id: string | null;
  current_percentage: number;
  target_percentage: number;
  estimated_remaining_minutes: number;
  interval_low_minutes: number;
  interval_high_minutes: number;
  predicted_completion_at: string | null;
  confidence_score: number;
  prediction_state: "charging" | "reached_target" | "paused" | "discharging" | "disconnected" | "stale";
  model_name: string;
  model_version: string;
  is_synthetic_model: boolean;
  features_snapshot: Record<string, unknown> | null;
  explanation: string | null;
  created_at: string;
}

export interface ModelMetrics {
  model_name: string;
  mae: number;
  rmse: number;
  r2: number;
  mae_ci_low: number | null;
  mae_ci_high: number | null;
  r2_ci_low: number | null;
  r2_ci_high: number | null;
  train_seconds: number | null;
  inference_ms_per_sample: number | null;
  model_size_kb: number | null;
}

export interface SliceMetric {
  slice_name: string;
  slice_value: string;
  count: number;
  mae: number;
  rmse: number;
}

export interface ModelInfo {
  trained: boolean;
  completed_sessions_available: number;
  min_sessions_required: number;
  selected_model: string | null;
  model_version: string | null;
  trained_at: string | null;
  is_synthetic_data: boolean;
  data_disclaimer: string;
  dataset_rows: number;
  dataset_sessions: number;
  train_rows: number;
  test_rows: number;
  split_strategy: string;
  features: string[];
  comparisons: ModelMetrics[];
  feature_importances: Record<string, number>;
  slice_metrics: SliceMetric[];
  residual_summary: Record<string, number>;
}

export interface NotificationItem {
  id: string;
  device_id: string | null;
  device_name: string | null;
  session_id: string | null;
  notification_type: string;
  severity: "info" | "success" | "warning" | "danger";
  title: string;
  message: string;
  status: "unread" | "read" | "snoozed" | "dismissed";
  is_alarm: boolean;
  alarm_sound: string | null;
  snoozed_until: string | null;
  scheduled_for: string;
  dispatched_at: string | null;
  read_at: string | null;
  dismissed_at: string | null;
  delivery_channels: Record<string, unknown> | null;
  is_demo: boolean;
  created_at: string;
}

export interface ScheduledReminder {
  id: string;
  device_id: string | null;
  device_name: string | null;
  label: string;
  reminder_hour: number;
  reminder_minute: number;
  days_of_week: number[];
  target_percentage: number;
  is_active: boolean;
  last_triggered_at: string | null;
  created_at: string;
}

export interface PushConfig {
  web_push_configured: boolean;
  vapid_public_key: string | null;
  smtp_configured: boolean;
  telegram_configured: boolean;
  desktop_alarm_available: boolean;
  desktop_alarm_platform: string | null;
  desktop_alarm_player: string | null;
  desktop_notifier_available: boolean;
  desktop_alarm_formats: string[];
  desktop_alarm_reason: string | null;
  note: string;
}

export interface OverviewMetrics {
  total_devices: number;
  live_devices: number;
  demo_devices: number;
  charging_devices: number;
  fully_charged_devices: number;
  stale_devices: number;
  avg_charging_duration_minutes: number;
  total_charging_sessions: number;
  overnight_sessions: number;
  overnight_percentage: number;
  avg_plugged_after_target_minutes: number;
  avg_charging_rate_pct_per_min: number;
  charging_habit_score: number;
  habit_score_breakdown: Record<string, number>;
  contains_demo_data: boolean;
  active_sessions_count: number;
}

export interface TrendPoint {
  bucket: string;
  label: string;
  sessions: number;
  avg_duration_minutes: number;
  overnight_sessions: number;
  avg_plugged_after_target_minutes: number;
  avg_start_percentage: number;
  avg_end_percentage: number;
}

export interface DeviceComparisonItem {
  device_id: string;
  device_name: string;
  device_type: string;
  is_demo: boolean;
  sessions_count: number;
  avg_duration_minutes: number;
  avg_charging_rate: number;
  overnight_percentage: number;
  avg_plugged_after_target_minutes: number;
  current_percentage: number | null;
}

export interface DistributionBucket {
  label: string;
  count: number;
}

export interface CalendarDay {
  date: string;
  sessions: number;
  overnight_sessions: number;
  total_duration_minutes: number;
  intensity: number;
}

export interface TrendsResponse {
  granularity: string;
  days: number;
  series: TrendPoint[];
  device_comparison: DeviceComparisonItem[];
  duration_distribution: DistributionBucket[];
  start_battery_distribution: DistributionBucket[];
  hour_distribution: DistributionBucket[];
  calendar_heatmap: CalendarDay[];
  contains_demo_data: boolean;
}

export interface WeeklyReport {
  period_start: string;
  period_end: string;
  sessions_this_week: number;
  sessions_last_week: number;
  sessions_delta_pct: number | null;
  avg_duration_minutes: number;
  overnight_sessions: number;
  total_plugged_after_target_minutes: number;
  most_charged_device: string | null;
  habit_score: number;
  highlights: string[];
  contains_demo_data: boolean;
}

export interface Recommendation {
  id: string;
  device_id: string | null;
  device_name: string | null;
  rule_key: string;
  category: string;
  priority: "high" | "medium" | "low";
  title: string;
  message: string;
  evidence: Record<string, unknown> | null;
  suggested_action: string | null;
  is_dismissed: boolean;
  is_demo: boolean;
  created_at: string;
}

export interface AssistantResponse {
  answer: string;
  data_sources_used: string[];
  suggested_followups: string[];
  contains_demo_data: boolean;
}

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  database: string;
  ml_model_loaded: boolean;
  ml_model_name: string | null;
  ml_is_synthetic: boolean;
  smtp_configured: boolean;
  telegram_configured: boolean;
  web_push_configured: boolean;
  timestamp: string;
}

export interface NetworkInfo {
  lan_ip: string | null;
  mdns_hostname: string;
  api_url: string;
  readings_endpoint: string;
  web_url: string;
  mdns_api_url: string;
}
