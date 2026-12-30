// The access token lives only in memory. The refresh token is an httpOnly
// cookie that JavaScript cannot read.
let accessToken = null;
let refreshing = null;
let onSignedOut = () => {};

export const setAccessToken = (token) => { accessToken = token; };
export const setSignedOutHandler = (handler) => { onSignedOut = handler; };

export class ApiError extends Error {
  constructor(status, data) {
    super(describe(status, data));
    this.status = status;
  }
}

function describe(status, data) {
  if (status === 429) return "Too many requests. Wait a minute and try again.";
  if (data?.detail) return String(data.detail);
  if (data && typeof data === "object") {
    return Object.entries(data)
      .map(([field, messages]) => {
        const text = [].concat(messages).join(" ");
        return field === "non_field_errors" ? text : `${field.replaceAll("_", " ")}: ${text}`;
      })
      .join(" · ");
  }
  return "Something went wrong. Please try again.";
}

async function send(path, { method = "GET", body } = {}) {
  const headers = {};
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  if (body && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(`/api${path}`, { method, headers, body });
  } catch {
    throw new ApiError(0, { detail: "Cannot reach the server. Check your connection." });
  }
  const data = response.status === 204 ? null : await response.json().catch(() => null);
  return { response, data };
}

/** Get a new access token. Returns false when the user is not signed in. */
export function refresh() {
  // Refresh tokens rotate, so only one request may run at a time, across tabs too.
  const run = async () => {
    const { response, data } = await send("/auth/refresh/", { method: "POST" });
    if (response.status === 401) {
      accessToken = null;
      return false;
    }
    if (!response.ok) throw new ApiError(response.status, data);
    accessToken = data.access;
    return true;
  };
  refreshing ??= (navigator.locks ? navigator.locks.request("auth-refresh", run) : run())
    .finally(() => { refreshing = null; });
  return refreshing;
}

export async function api(path, options) {
  let { response, data } = await send(path, options);
  if (response.status === 401 && accessToken) {
    if (await refresh()) {
      ({ response, data } = await send(path, options));
    } else {
      onSignedOut();
      // Public pages still work after the session ends.
      ({ response, data } = await send(path, options));
    }
  }
  if (!response.ok) throw new ApiError(response.status, data);
  return data;
}
