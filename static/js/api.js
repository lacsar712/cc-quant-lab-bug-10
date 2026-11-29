const JSON_HEADERS = { "Content-Type": "application/json" };

async function parseJson(res) {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data.detail || data.error || res.statusText;
    throw new Error(msg);
  }
  return data;
}

export const api = {
  async me() {
    return parseJson(await fetch("/api/me"));
  },
  async overview() {
    return parseJson(await fetch("/api/overview"));
  },
  async symbolTree() {
    return parseJson(await fetch("/api/symbols/tree"));
  },
  async symbols() {
    return parseJson(await fetch("/api/symbols"));
  },
  async symbolDetail(id) {
    return parseJson(await fetch(`/api/symbols/${id}`));
  },
  async loadSymbol(id) {
    return parseJson(await fetch(`/api/symbols/${id}/load`, { method: "POST" }));
  },
  async klines(id, limit) {
    const q = limit ? `?limit=${limit}` : "";
    return parseJson(await fetch(`/api/symbols/${id}/klines${q}`));
  },
  async strategies() {
    return parseJson(await fetch("/api/strategies"));
  },
  async logout() {
    await fetch("/api/logout", { method: "POST" });
    window.location.href = "/login";
  },
};
