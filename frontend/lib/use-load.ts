"use client";

import { useCallback, useEffect, useState } from "react";

/** Loads data when `key` changes. Keeps showing the old data while the new data arrives. */
export function useLoad<T>(load: () => Promise<T>, key = "") {
  const [state, setState] = useState<{ data?: T; error?: Error; loading: boolean }>({ loading: true });
  const [attempt, setAttempt] = useState(0);
  const run = useCallback(load, [key]);

  useEffect(() => {
    let current = true;
    setState((old) => ({ data: old.data, loading: true }));
    run().then(
      (data) => current && setState({ data, loading: false }),
      (error: Error) => current && setState((old) => ({ data: old.data, error, loading: false })),
    );
    return () => {
      current = false;
    };
  }, [run, attempt]);

  return { ...state, reload: useCallback(() => setAttempt((n) => n + 1), []) };
}
