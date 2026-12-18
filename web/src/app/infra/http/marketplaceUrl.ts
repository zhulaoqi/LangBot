import { systemInfo } from '@/app/infra/http';

/** In-app market. Local registries have no Space page to open. */
export function marketplaceBrowseUrl(
  params: Record<string, string | undefined>,
): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value) search.set(key, value);
  }
  const query = search.toString();
  const remote = systemInfo.cloud_service_url.replace(/\/$/, '');
  if (!remote) {
    return query ? `/home/add-extension?${query}` : '/home/add-extension';
  }
  return query ? `${remote}/market?${query}` : `${remote}/market`;
}

/** Space detail page. Empty when this instance serves its own registry. */
export function marketplaceDetailUrl(author: string, name: string): string {
  const remote = systemInfo.cloud_service_url.replace(/\/$/, '');
  if (!remote) return '';
  return `${remote}/market/${encodeURIComponent(author)}/${encodeURIComponent(
    name,
  )}`;
}
