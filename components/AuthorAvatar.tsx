import { authorInitials, avatarToneClass, safeHttpUrl } from "@/lib/format";

export function AuthorAvatar({
  name,
  photoUrl,
  size = "md",
}: {
  name: string;
  photoUrl?: string | null;
  size?: "md" | "lg";
}) {
  const className = size === "lg" ? "avatar avatar-lg" : "avatar";
  const safePhoto = safeHttpUrl(photoUrl);
  if (safePhoto) {
    const px = size === "lg" ? 84 : 48;
    return (
      <img
        className={className}
        src={safePhoto}
        alt=""
        width={px}
        height={px}
        referrerPolicy="no-referrer"
      />
    );
  }
  return (
    <div className={`${className} avatar-fallback ${avatarToneClass(name)}`} aria-hidden="true">
      {authorInitials(name)}
    </div>
  );
}