"use client";

import { useEffect, useState } from "react";
import { apiClient } from "@/lib/api-client";

interface StatementFileState {
  /** Same-origin blob URL, safe to embed in <iframe>/<img>. */
  url: string | null;
  contentType: string | null;
  isLoading: boolean;
  error: string | null;
}

const INITIAL: StatementFileState = {
  url: null,
  contentType: null,
  isLoading: false,
  error: null,
};

/**
 * Fetches the original statement file with the Authorization header and exposes it as a blob URL.
 * Embedding the backend URL directly in an iframe is blocked by X-Frame-Options and would
 * require leaking the JWT in the query string.
 */
export function useStatementFileUrl(statementId: number | string | null | undefined) {
  const [state, setState] = useState<StatementFileState>(INITIAL);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (statementId === null || statementId === undefined || statementId === "") {
      return;
    }

    let objectUrl: string | null = null;
    let cancelled = false;

    // eslint-disable-next-line react-hooks/set-state-in-effect
    setState({ ...INITIAL, isLoading: true });

    apiClient
      .get<Blob>(`/api/financial-statements/${statementId}/file`, {
        responseType: "blob",
        timeout: 120000,
      })
      .then((response) => {
        if (cancelled) return;
        const blob = response.data;
        objectUrl = URL.createObjectURL(blob);
        setState({
          url: objectUrl,
          contentType: blob.type || (response.headers["content-type"] as string | undefined) || null,
          isLoading: false,
          error: null,
        });
      })
      .catch(() => {
        if (cancelled) return;
        setState({
          url: null,
          contentType: null,
          isLoading: false,
          error: "Không tải được tài liệu gốc. Vui lòng thử lại.",
        });
      });

    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [statementId, reloadKey]);

  return {
    ...state,
    reload: () => setReloadKey((k) => k + 1),
  };
}
