import Link from "next/link";
import type { ComponentProps } from "react";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "danger-outline";
type Size = "md" | "sm";

const base =
  "btn inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition-colors disabled:opacity-60 disabled:cursor-not-allowed";

const sizes: Record<Size, string> = {
  md: "px-4 py-2.5 text-sm",
  sm: "px-3 py-1.5 text-sm",
};

const variants: Record<Variant, string> = {
  primary: "bg-btn text-on-btn shadow-sm hover:bg-btn-hover",
  secondary: "border border-line bg-surface text-ink shadow-sm hover:border-booked hover:bg-booked-soft",
  ghost: "bg-booked-soft text-ink hover:bg-booked-soft/70 hover:text-booked",
  danger: "bg-danger text-white shadow-sm hover:brightness-110",
  "danger-outline": "border border-danger/40 bg-surface text-danger shadow-sm hover:bg-danger hover:text-white",
};

type Props = { variant?: Variant; size?: Size };

export function Button({ variant = "primary", size = "md", className = "", ...props }: ComponentProps<"button"> & Props) {
  return <button className={`${base} ${sizes[size]} ${variants[variant]} ${className}`} {...props} />;
}

export function LinkButton({
  variant = "primary",
  size = "md",
  className = "",
  ...props
}: ComponentProps<typeof Link> & Props) {
  return <Link className={`${base} ${sizes[size]} ${variants[variant]} ${className}`} {...props} />;
}
