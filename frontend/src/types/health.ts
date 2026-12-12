export interface DatabaseHealth {
  connected: boolean | null;
  name: string | null;
  read_only: boolean | null;
}

export interface SchemaHealth {
  name: string;
  exists: boolean;
  table_count: number;
  procedure_count: number;
  missing_objects: string[];
}

export interface ReadinessResponse {
  status: 'ready' | 'not_ready';
  database: DatabaseHealth;
  schemas: SchemaHealth[];
  error_code: string | null;
}

export type LiveState = 'unknown' | 'alive' | 'unreachable';
export interface HealthSnapshot {
  live: LiveState;
  ready: ReadinessResponse | null;
  requestError: 'LIVE_UNAVAILABLE' | 'READY_UNAVAILABLE' | null;
  checkedAt: string;
}
