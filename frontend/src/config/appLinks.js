export function adminAppUrl(path, currentUrl = window.location.href, configuredUrl = import.meta.env?.VITE_ADMIN_APP_URL) {
  const destination = new URL(configuredUrl || "/", currentUrl);
  if (!configuredUrl) destination.port = "5174";
  destination.hash = path;
  return destination.href;
}
