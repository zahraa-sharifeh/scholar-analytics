"use client";

import { useEffect, useState } from "react";

/** Renders a fixed-locale datetime only after mount, avoiding SSR/client locale mismatch. */
export function ClientDateTime({ iso }: { iso: string }) {
  const [text, setText] = useState<string | null>(null);

  useEffect(() => {
    setText(
      new Date(iso).toLocaleString("en-US", {
        dateStyle: "medium",
        timeStyle: "short",
      }),
    );
  }, [iso]);

  return <>{text ?? "…"}</>;
}