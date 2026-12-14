/** Point product help links at this deployment's /docs site. */

export function localDocsHref(url: string): string {
  if (!url) return url;
  return url.replace(/^https:\/\/langbot\.app\/docs(?=\/|$)/, '/docs');
}
