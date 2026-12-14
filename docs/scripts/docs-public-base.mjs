const OFFICIAL_ORIGIN = "https://langbot.app";

/** Host used in published documentation links. Unset keeps the official site. */
export function docsLinkOrigin() {
  if (!Object.hasOwn(process.env, "DOCS_LINK_ORIGIN")) return OFFICIAL_ORIGIN;
  return process.env.DOCS_LINK_ORIGIN.replace(/\/$/, "");
}

/** `/docs` on the official site, or on the host selected by DOCS_LINK_ORIGIN. */
export function docsPublicBase() {
  return `${docsLinkOrigin()}/docs`;
}
