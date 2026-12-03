// Mirror of query_engine/contract.py (contract 1.0). A change there is a breaking change here.

export const SUPPORTED_CONTRACT_MAJOR = 1;

export type ColumnType = 'text' | 'int' | 'float' | 'pct' | 'season' | 'week' | 'date' | 'player' | 'team';
export type ChartKind = 'bar' | 'line' | 'scatter' | 'none';
export type ErrorCode =
  | 'ambiguous'
  | 'no_data'
  | 'invalid_sql'
  | 'provider'
  | 'timeout'
  | 'rate_limited'
  | 'bad_request';
export type Cell = string | number | boolean | null;
export type Row = Record<string, Cell>;

export interface PriorTurn {
  question: string;
  sql?: string | null;
}

export interface QueryRequest {
  question: string;
  include_sql?: boolean;
  context?: PriorTurn[];
}

export interface Column {
  key: string;
  label: string;
  type: ColumnType;
  unit?: string | null;
  decimals?: number | null;
}

export interface ChartSpec {
  kind: ChartKind;
  x: string;
  y: string | string[];
  series?: string | null;
  label?: string | null;
  title?: string | null;
  subtitle?: string | null;
  invertY?: boolean;
}

export interface Chip {
  label: string;
  value: string;
}

export interface PlayerEntity {
  gsis_id: string;
  name: string;
  position?: string | null;
  team?: string | null;
  headshot_url?: string | null;
}

export interface TeamEntity {
  abbr: string;
  name: string;
  color?: string | null;
  color2?: string | null;
  logo_url?: string | null;
}

export interface Entities {
  players: PlayerEntity[];
  teams: TeamEntity[];
}

export interface Timing {
  llm_ms: number;
  db_ms: number;
  total_ms: number;
}

export interface QueryError {
  code: ErrorCode;
  message: string;
  options: string[];
}

export interface QueryResponse {
  contract_version: string;
  success: boolean;
  question: string;
  answer?: string | null;
  interpretation: Chip[];
  columns: Column[];
  rows: Row[];
  row_count: number;
  truncated: boolean;
  chart?: ChartSpec | null;
  entities: Entities;
  suggestions: string[];
  sql?: string | null;
  timing: Timing;
  error?: QueryError | null;
}

export const NUMERIC_TYPES: ReadonlySet<ColumnType> = new Set(['int', 'float', 'pct']);
export const LABEL_TYPES: ReadonlySet<ColumnType> = new Set(['player', 'team', 'text']);
export const TIME_TYPES: ReadonlySet<ColumnType> = new Set(['season', 'week', 'date']);
