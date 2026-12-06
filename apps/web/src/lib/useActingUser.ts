import { useSyncExternalStore } from "react";

import { actingUser } from "./api";

function subscribe(cb: () => void) {
  window.addEventListener("railsight:user", cb);
  window.addEventListener("storage", cb);
  return () => {
    window.removeEventListener("railsight:user", cb);
    window.removeEventListener("storage", cb);
  };
}

export function useActingUser(): [string | null, (id: string) => void] {
  const id = useSyncExternalStore(subscribe, actingUser.get, () => null);
  return [id, actingUser.set];
}
