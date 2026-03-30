import { proxyControlPlane } from '../../_lib';

export const dynamic = 'force-dynamic';

export async function POST(request: Request) {
  const body = await request.text();
  const operatorToken =
    process.env.CONTROL_PLANE_OPERATOR_TOKEN ||
    process.env.CONTROL_PLANE_ADMIN_TOKEN ||
    process.env.CONTROL_PLANE_API_TOKEN ||
    'dev-operator-token';

  return proxyControlPlane('/api/control/inventory/refresh', operatorToken, {
    method: 'POST',
    body,
  });
}
