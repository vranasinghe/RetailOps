import { cn } from "@/lib/cn";

type ButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  tone?: "primary" | "quiet" | "danger";
};

export function Button({ className, tone = "primary", type = "button", ...props }: ButtonProps) {
  const tones = {
    primary: "bg-emerald text-white hover:bg-[#047857]",
    quiet: "bg-white text-ink border border-line hover:bg-canvas",
    danger: "bg-white text-danger border border-danger hover:bg-red-50",
  };
  return (
    <button
      type={type}
      className={cn(
        "inline-flex min-h-10 items-center justify-center rounded-md px-3 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50",
        tones[tone],
        className,
      )}
      {...props}
    />
  );
}
