import { proxyControlPlane, proxyControlPlaneStream } from '../../../_lib';

export const dynamic = 'force-dynamic';

export const runtime = 'nodejs';

export async function GET(
  request: Request,
  { params }: { params: Promise<{ jobId: string }> },
) {
  const { jobId } = await params;
  const viewerToken = process.env.CONTROL_PLANE_VIEWER_TOKEN || 'dev-viewer-token';
  const url = new URL(request.url);
  const search = url.search || '';
  const stream = url.searchParams.get('stream') === '1' || url.searchParams.get('stream') === 'true';
  const path = `/api/control/jobs/${jobId}/events${search}`;

  if (stream) {
    return proxyControlPlaneStream(path, viewerToken);
  }

  return proxyControlPlane(path, viewerToken);
}
