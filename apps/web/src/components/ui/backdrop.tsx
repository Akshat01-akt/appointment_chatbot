export function Backdrop({ className = "" }: { className?: string }) {
  return (
    <div aria-hidden className={`backdrop ${className}`}>
      <span />
      <span />
      <span />
    </div>
  );
}
