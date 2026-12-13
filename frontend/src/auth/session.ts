export type DemoUserId = 'USER_1' | 'USER_2' | 'USER_3';
export type ReportMethod = 'EMBED' | 'EXTERNAL' | 'LOCAL';

export interface ReportSession {
  userId: DemoUserId;
  userName: 'User 1' | 'User 2' | 'User 3';
  role: 'REPORT_VIEWER';
  method: ReportMethod;
}

export const DEMO_USERS = [
  { id: 'USER_1', name: 'User 1', method: 'EMBED' },
  { id: 'USER_2', name: 'User 2', method: 'EXTERNAL' },
  { id: 'USER_3', name: 'User 3', method: 'LOCAL' },
] as const;

export const SESSION_KEY = 'demo-report-session';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function createSession(userId: DemoUserId): ReportSession {
  const user = DEMO_USERS.find(item => item.id === userId);
  if (!user) throw new Error('Người dùng không hợp lệ.');
  return {
    userId: user.id,
    userName: user.name,
    role: 'REPORT_VIEWER',
    method: user.method,
  };
}

export function saveSession(session: ReportSession): void {
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

export function readSession(): ReportSession | null {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const value: unknown = JSON.parse(raw);
    if (!isRecord(value)) return null;
    if (value.role !== 'REPORT_VIEWER') return null;
    if (value.userId !== 'USER_1'
      && value.userId !== 'USER_2'
      && value.userId !== 'USER_3') return null;
    const expected = createSession(value.userId);
    if (value.userName !== expected.userName || value.method !== expected.method) {
      return null;
    }
    return expected;
  } catch {
    return null;
  }
}

export function clearSession(): void {
  sessionStorage.removeItem(SESSION_KEY);
}
