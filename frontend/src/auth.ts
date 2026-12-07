import { UserManager, WebStorageStateStore } from "oidc-client-ts";

const authority = import.meta.env.VITE_OIDC_AUTHORITY as string | undefined;
const clientId = import.meta.env.VITE_OIDC_CLIENT_ID as string | undefined;
const audience = import.meta.env.VITE_OIDC_API_SCOPE as string | undefined;
const manager = authority && clientId ? new UserManager({
  authority,
  client_id: clientId,
  redirect_uri: `${window.location.origin}/auth/callback`,
  post_logout_redirect_uri: window.location.origin,
  response_type: "code",
  scope: ["openid", "profile", "email", audience].filter(Boolean).join(" "),
  userStore: new WebStorageStateStore({ store: window.sessionStorage }),
  stateStore: new WebStorageStateStore({ store: window.sessionStorage }),
  automaticSilentRenew: true,
  loadUserInfo: false,
}) : null;
export const oidcEnabled = manager !== null;

let callback: Promise<string | null> | null = null;
let redirectStarted = false;

export async function getAccessToken(): Promise<string | null> {
  if (!manager) return null;
  if (window.location.pathname === "/auth/callback" && !callback) {
    callback ??= manager.signinRedirectCallback().then((user) => {
      window.history.replaceState({}, document.title, "/");
      return user.access_token;
    });
    return callback;
  }
  if (window.location.pathname === "/auth/callback" && callback) return callback;
  const user = await manager.getUser();
  if (!user || user.expired) return null;
  return user.access_token;
}

export async function signIn(): Promise<void> {
  if (manager && !redirectStarted) {
    redirectStarted = true;
    await manager.signinRedirect();
  }
}

export async function signOut(): Promise<void> {
  const user = await manager?.getUser();
  if (manager && user) await manager.signoutRedirect({ id_token_hint: user.id_token });
}
