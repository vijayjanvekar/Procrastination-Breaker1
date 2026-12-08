export async function api(path, method = "GET", body) {
  const token = sessionStorage.getItem("pb-session");
  let response;
  try {
    response = await fetch(
      (import.meta.env.VITE_API_URL || "http://localhost:8000") + "/api" + path,
      {
        method,
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: "Bearer " + token } : {}),
        },
        body: body === undefined ? undefined : JSON.stringify(body),
      },
    );
  } catch {
    throw Error(
      "Could not reach the server. Check your connection or try again after it wakes up.",
    );
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && token)
      window.dispatchEvent(new Event("session-expired"));
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : data.detail?.[0]?.msg || "Request failed. Please try again.",
    );
  }
  return data;
}
