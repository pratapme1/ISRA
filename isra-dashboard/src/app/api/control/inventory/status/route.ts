import { proxyControlPlane } from '../../_lib';

export const dynamic = 'force-dynamic';

export async function GET() {
  return proxyControlPlane(
    '/api/control/inventory/status',
    process.env.CONTROL_PLANE_VIEWER_TOKEN || 'dev-viewer-token',
  );
}
