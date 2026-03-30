// eslint-disable-next-line @typescript-eslint/no-explicit-any
import { createClient } from '@supabase/supabase-js';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

// Server-side cache — prevents hammering Supabase on every 5s browser poll
interface CacheEntry { data: unknown; ts: number }
let _cache: CacheEntry | null = null;
const CACHE_TTL_MS = 15_000;

async function fetchSnapshot() {
  const supabaseUrl = process.env.SUPABASE_URL;
  const supabaseKey = process.env.SUPABASE_SERVICE_ROLE_KEY;

  if (!supabaseUrl || !supabaseKey) {
    throw new Error('Supabase server-side credentials are not configured.');
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const supabase = createClient<any, any>(supabaseUrl, supabaseKey, {
    db: { schema: 'isra' },
  });

  const [artifactsResult, endpointsResult, jobsResult] = await Promise.all([
    supabase.from('inventory').select('*').neq('status', 'removed').order('name').limit(5000),
    supabase.from('endpoints').select('*').order('hostname'),
    supabase
      .from('removal_tasks')
      .select('*')
      .order('created_at', { ascending: false })
      .limit(200),
  ]);

  if (artifactsResult.error) throw new Error(artifactsResult.error.message);
  if (endpointsResult.error) throw new Error(endpointsResult.error.message);
  if (jobsResult.error) throw new Error(jobsResult.error.message);

  return {
    artifacts: artifactsResult.data ?? [],
    endpoints: endpointsResult.data ?? [],
    jobs: jobsResult.data ?? [],
    workers: [],
  };
}

export async function GET() {
  // Serve from cache if still fresh
  if (_cache && Date.now() - _cache.ts < CACHE_TTL_MS) {
    return Response.json(_cache.data, { headers: { 'Cache-Control': 'no-store' } });
  }

  // Retry up to 2 times on transient Supabase fetch errors
  let lastError: Error | null = null;
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      if (attempt > 0) await new Promise((r) => setTimeout(r, 500 * attempt));
      const data = await fetchSnapshot();
      _cache = { data, ts: Date.now() };
      return Response.json(data, { headers: { 'Cache-Control': 'no-store' } });
    } catch (err) {
      lastError = err instanceof Error ? err : new Error(String(err));
    }
  }

  // All retries failed — return stale cache if available, otherwise error
  if (_cache) {
    return Response.json(_cache.data, { headers: { 'Cache-Control': 'no-store' } });
  }

  return Response.json(
    { error: lastError?.message ?? 'Failed to load snapshot.' },
    { status: 500 },
  );
}
