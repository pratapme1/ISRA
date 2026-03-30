import { controlPlaneErrorResponse, getOperatorTokenOrThrow, proxyControlPlane } from '../../_lib';

export const dynamic = 'force-dynamic';

export async function POST(request: Request) {
  const body = await request.text();
  try {
    return proxyControlPlane('/api/control/inventory/refresh', getOperatorTokenOrThrow(), {
      method: 'POST',
      body,
    });
  } catch (error) {
    return controlPlaneErrorResponse(503, error instanceof Error ? error.message : 'Control plane token is not configured.');
  }
}
