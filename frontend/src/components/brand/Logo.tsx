import { motion } from "framer-motion";
import { cn } from "../../lib/cn";

export function Logo({
  className,
  size = "md",
  showText = true,
}: {
  className?: string;
  size?: "sm" | "md" | "lg";
  showText?: boolean;
}) {
  const dim = size === "sm" ? 28 : size === "lg" ? 42 : 34;
  return (
    <div className={cn("inline-flex items-center gap-2.5 select-none", className)}>
      <motion.div
        whileHover={{ scale: 1.06, rotate: -3 }}
        transition={{ type: "spring", stiffness: 360, damping: 20 }}
        className="relative flex items-center justify-center rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)] shadow-sm"
        style={{ width: dim, height: dim }}
      >
        <svg width={dim * 0.62} height={dim * 0.62} viewBox="0 0 24 24" fill="none">
          <defs>
            <linearGradient id="cwLogoGrad" x1="4" y1="2" x2="20" y2="22" gradientUnits="userSpaceOnUse">
              <stop stopColor="var(--cw-accent)" />
              <stop offset="1" stopColor="var(--cw-accent-2)" />
            </linearGradient>
          </defs>
          <motion.path
            d="M13.2 2L4.5 13.2H11.4L10.8 22L19.5 10.8H12.6L13.2 2Z"
            fill="url(#cwLogoGrad)"
            initial={{ opacity: 0.85 }}
            animate={{ opacity: [0.82, 1, 0.82] }}
            transition={{ duration: 2.8, repeat: Infinity, ease: "easeInOut" }}
          />
        </svg>
        <span className="absolute -bottom-0.5 -right-0.5 h-2 w-2 rounded-full bg-[var(--cw-accent)] ring-2 ring-[var(--cw-bg)]" />
      </motion.div>
      {showText && (
        <span className="font-display font-bold tracking-tight text-[var(--cw-text)]" style={{ fontSize: size === "lg" ? "1.25rem" : size === "sm" ? "0.95rem" : "1.08rem" }}>
          ChargeWise <span className="cw-text-gradient font-semibold">AI</span>
        </span>
      )}
    </div>
  );
}
