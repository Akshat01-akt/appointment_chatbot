export function Loading({ className = "", children }: { className?: string; children: React.ReactNode }) {
  return (
    <p className={`loading ${className}`} role="status">
      {children}
    </p>
  );
}
