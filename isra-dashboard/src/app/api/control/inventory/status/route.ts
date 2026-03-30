import { controlPlaneErrorResponse, getViewerTokenOrThrow, proxyControlPlane } from '../../_lib';

export const dynamic = 'force-dynamic';

export async function GET() {
  try {
    return proxyControlPlane('/api/control/inventory/status', getViewerTokenOrThrow());
  } catch (error) {
    return controlPlaneErrorResponse(503, error instanceof Error ? error.message : 'Control plane token is not configured.');
  }
}
