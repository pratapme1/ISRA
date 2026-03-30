import { proxyControlPlane } from '../_lib';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function GET() {
  const viewerToken =
    process.env.CONTROL_PLANE_VIEWER_TOKEN ||
    process.env.CONTROL_PLANE_ADMIN_TOKEN ||
    process.env.CONTROL_PLANE_API_TOKEN ||
    'dev-viewer-token';

  return proxyControlPlane('/api/control/snapshot', viewerToken);
}
