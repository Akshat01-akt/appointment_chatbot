export function PageHeader({ title, description }: { title: string; description?: string }) {
  return (
    <header className="mb-6">
      <h1 className="font-display text-3xl font-bold tracking-tight">{title}</h1>
      <span aria-hidden className="header-rule" />
      {description ? <p className="mt-1 text-slate">{description}</p> : null}
    </header>
  );
}
