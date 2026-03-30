import { controlPlaneErrorResponse, getViewerTokenOrThrow, proxyControlPlane, proxyControlPlaneStream } from '../../../_lib';

export const dynamic = 'force-dynamic';

export const runtime = 'nodejs';

export async function GET(
  request: Request,
  { params }: { params: Promise<{ jobId: string }> },
) {
  const { jobId } = await params;
  const url = new URL(request.url);
  const search = url.search || '';
  const stream = url.searchParams.get('stream') === '1' || url.searchParams.get('stream') === 'true';
  const path = `/api/control/jobs/${jobId}/events${search}`;
  try {
    const viewerToken = getViewerTokenOrThrow();
    if (stream) {
      return proxyControlPlaneStream(path, viewerToken);
    }

    return proxyControlPlane(path, viewerToken);
  } catch (error) {
    return controlPlaneErrorResponse(503, error instanceof Error ? error.message : 'Control plane token is not configured.');
  }
}
