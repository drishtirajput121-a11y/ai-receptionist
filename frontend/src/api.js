export async function api(path, options = {}) {
  const token = localStorage.getItem("token");
  const res = await fetch(`/api/${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(token && { Authorization: `Bearer ${token}` }) },
  });
  if (res.status === 401 && token) { localStorage.removeItem("token"); location.reload(); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Something went wrong. Try again.");
  return data;
}
export const button = "rounded bg-lagoon px-4 py-2 text-white disabled:opacity-50";
