import { useCallback, useEffect, useState } from "react";
import { ApiError, api } from "./api";
import { Auth } from "./Auth";
import { Board } from "./Board";
import type { Member } from "./types";

function useHash(): string {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const update = (): void => setHash(window.location.hash);
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return hash;
}

export function App() {
  // undefined while the session is being checked, null when signed out.
  const [me, setMe] = useState<Member | null | undefined>(undefined);
  const hash = useHash();

  useEffect(() => {
    api
      .me()
      .then(setMe)
      .catch(() => setMe(null));
  }, []);

  // Keep the URL in step with the session: the board at #/, the auth screens otherwise.
  const route = me ? "#/" : hash === "#/register" ? "#/register" : "#/login";
  useEffect(() => {
    if (me !== undefined && hash !== route) window.location.replace(route);
  }, [me, hash, route]);

  const onError = useCallback((err: unknown): boolean => {
    const lostSession = err instanceof ApiError && err.status === 401;
    if (lostSession) setMe(null);
    return lostSession;
  }, []);

  if (me === undefined) return null;
  if (me === null) return <Auth key={route} mode={route === "#/register" ? "register" : "login"} onDone={setMe} />;
  return <Board me={me} onLogout={() => void api.logout().finally(() => setMe(null))} onError={onError} />;
}
