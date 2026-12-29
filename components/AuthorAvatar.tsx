"use client";

import { useEffect, useState } from "react";
import { authorInitials, avatarToneClass, safeHttpUrl } from "@/lib/format";
import { scholarPhotoUrl } from "@/lib/samples";

export function AuthorAvatar({
  name,
  photoUrl,
  scholarId,
  size = "md",
}: {
  name: string;
  photoUrl?: string | null;
  scholarId?: string | null;
  size?: "md" | "lg";
}) {
  const className = size === "lg" ? "avatar avatar-lg" : "avatar";
  const fallbackPhoto =
    scholarId && !scholarId.startsWith("local-") ? scholarPhotoUrl(scholarId) : null;
  const safePhoto = safeHttpUrl(photoUrl) ?? safeHttpUrl(fallbackPhoto);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [safePhoto]);

  if (safePhoto && !failed) {
    const px = size === "lg" ? 84 : 48;
    return (
      <img
        className={className}
        src={safePhoto}
        alt={`${name} profile photo`}
        width={px}
        height={px}
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
      />
    );
  }
  return (
    <div className={`${className} avatar-fallback ${avatarToneClass(name)}`} aria-hidden="true">
      {authorInitials(name)}
    </div>
  );
}
