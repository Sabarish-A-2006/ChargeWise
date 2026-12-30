import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowLeft, CheckCircle2, KeyRound, Lock, Mail, ShieldCheck, User } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { apiFetch } from "../lib/api";
import { Logo } from "../components/brand/Logo";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";

type Mode = "login" | "register" | "forgot" | "reset";

function GoogleMark() {
  return (
    <svg aria-hidden="true" className="h-5 w-5 shrink-0" viewBox="0 0 48 48">
      <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.61 17.74 9.5 24 9.5Z" />
      <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.25 5.48-4.71 7.18l7.2 5.59c4.2-3.88 7.55-9.62 7.55-17.24Z" />
      <path fill="#FBBC05" d="M10.54 28.59a14.5 14.5 0 0 1 0-9.18l-7.98-6.19a23.9 23.9 0 0 0 0 21.56l7.98-6.19Z" />
      <path fill="#34A853" d="M24 48c6.47 0 11.9-2.13 15.88-5.79l-7.2-5.59c-2 1.34-4.57 2.13-8.68 2.13-6.26 0-11.57-4.11-13.46-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48Z" />
    </svg>
  );
}

export function AuthPage() {
  const [params] = useSearchParams();
  const initialMode = params.get("mode") === "register" ? "register" : "login";
  const [mode, setMode] = useState<Mode>(initialMode);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [previewToken, setPreviewToken] = useState<string | null>(null);

  const { login, register, signInWithGooglePopup, startGoogleRedirect, completeGoogleRedirect } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = (location.state as { from?: string } | null)?.from || "/dashboard";

  useEffect(() => {
    let active = true;
    completeGoogleRedirect()
      .then((completed) => {
        if (active && completed) navigate(redirectTo, { replace: true });
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Google sign-in failed.");
      });
    return () => {
      active = false;
    };
  }, [completeGoogleRedirect, navigate, redirectTo]);

  const handleGoogleSignIn = async () => {
    setError(null);
    setInfo(null);
    setGoogleLoading(true);
    try {
      const mobileBrowser =
        /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) ||
        window.matchMedia("(pointer: coarse)").matches;
      if (mobileBrowser) {
        await startGoogleRedirect();
        return;
      }
      await signInWithGooglePopup();
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Google sign-in failed.");
    } finally {
      setGoogleLoading(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setLoading(true);
    try {
      if (mode === "login") {
        await login(email, password);
        navigate(redirectTo, { replace: true });
      } else if (mode === "register") {
        if (password.length < 8) {
          throw new Error("Password must be at least 8 characters long.");
        }
        await register(fullName, email, password);
        navigate("/dashboard", { replace: true });
      } else if (mode === "forgot") {
        const res = await apiFetch<{ message: string; reset_token_preview?: string }>(
          "/api/auth/forgot-password",
          { method: "POST", auth: false, body: JSON.stringify({ email }) }
        );
        setInfo(res.message);
        if (res.reset_token_preview) {
          setPreviewToken(res.reset_token_preview);
          setResetToken(res.reset_token_preview);
        }
      } else if (mode === "reset") {
        const res = await apiFetch<{ message: string }>("/api/auth/reset-password", {
          method: "POST",
          auth: false,
          body: JSON.stringify({ token: resetToken, new_password: newPassword }),
        });
        setInfo(res.message);
        setMode("login");
        setPassword("");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="cw-ambient-bg min-h-screen min-h-[100dvh] flex flex-col">
      <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-3 px-4 py-4 sm:px-6 sm:py-6">
        <Link to="/" aria-label="ChargeWise home">
          <Logo size="sm" />
        </Link>
        <Link to="/" className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--cw-text-secondary)] hover:text-[var(--cw-text)]">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Home
        </Link>
      </div>

      <div className="flex flex-1 items-center justify-center px-4 pb-16 pt-4">
        <motion.div
          key={mode}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25 }}
          className="w-full max-w-md rounded-3xl border border-[var(--cw-border-strong)] cw-glass p-5 shadow-2xl sm:p-7"
        >
          <div className="mb-6">
            <h1 className="font-display text-2xl font-bold text-[var(--cw-text)]">
              {mode === "login" && "Welcome back"}
              {mode === "register" && "Create your account"}
              {mode === "forgot" && "Reset your password"}
              {mode === "reset" && "Choose a new password"}
            </h1>
            <p className="mt-1 text-xs text-[var(--cw-text-secondary)]">
              {mode === "login" && "Sign in to monitor devices, predictions, and smart alarms."}
              {mode === "register" && "Passwords are protected with Argon2 hashing. Zero plaintext storage."}
              {mode === "forgot" && "Enter your email to generate a time-limited password reset token."}
              {mode === "reset" && "Enter your reset token and set a strong new password."}
            </p>
          </div>

          {error && (
            <div className="mb-4 rounded-xl border border-[var(--cw-danger)]/35 bg-[var(--cw-danger-soft)] px-3.5 py-2.5 text-xs text-[var(--cw-danger)]">
              {error}
            </div>
          )}
          {info && (
            <div className="mb-4 rounded-xl border border-[var(--cw-accent)]/35 bg-[var(--cw-accent-soft)] px-3.5 py-2.5 text-xs text-[var(--cw-text)] space-y-2">
              <div className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cw-accent)]" />
                <span>{info}</span>
              </div>
              {previewToken && mode === "forgot" && (
                <div className="rounded-lg bg-[var(--cw-bg)]/80 p-2 font-mono text-[11px] break-all">
                  <span className="block text-[10px] uppercase text-[var(--cw-warning)]">
                    Dev Mode Preview Token (SMTP not configured):
                  </span>
                  {previewToken}
                  <button
                    type="button"
                    onClick={() => setMode("reset")}
                    className="mt-1.5 block font-sans text-xs font-semibold text-[var(--cw-accent)] hover:underline cursor-pointer"
                  >
                    Proceed to reset form →
                  </button>
                </div>
              )}
            </div>
          )}

          {(mode === "login" || mode === "register") && (
            <div className="mb-5 space-y-4">
              <Button
                type="button"
                variant="outline"
                size="lg"
                className="w-full bg-[var(--cw-card)]"
                onClick={handleGoogleSignIn}
                loading={googleLoading}
                disabled={loading}
              >
                {!googleLoading && <GoogleMark />}
                Continue with Google
              </Button>
              <div className="flex items-center gap-3 text-[10px] text-[var(--cw-text-secondary)]">
                <span className="h-px flex-1 bg-[var(--cw-border-strong)]" />
                or continue with email
                <span className="h-px flex-1 bg-[var(--cw-border-strong)]" />
              </div>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <div className="relative">
                <Input
                  id="auth-name"
                  label="Full Name"
                  placeholder="Alex Rivera"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                  minLength={2}
                />
                <User className="pointer-events-none absolute right-3.5 top-9 h-4 w-4 text-[var(--cw-text-secondary)]/60" />
              </div>
            )}

            {(mode === "login" || mode === "register" || mode === "forgot") && (
              <div className="relative">
                <Input
                  id="auth-email"
                  label="Email Address"
                  type="email"
                  placeholder="you@domain.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
                <Mail className="pointer-events-none absolute right-3.5 top-9 h-4 w-4 text-[var(--cw-text-secondary)]/60" />
              </div>
            )}

            {(mode === "login" || mode === "register") && (
              <div className="relative">
                <Input
                  id="auth-password"
                  label="Password"
                  type="password"
                  placeholder={mode === "register" ? "At least 8 characters" : "Enter your password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  minLength={mode === "register" ? 8 : 1}
                />
                <Lock className="pointer-events-none absolute right-3.5 top-9 h-4 w-4 text-[var(--cw-text-secondary)]/60" />
              </div>
            )}

            {mode === "reset" && (
              <>
                <div className="relative">
                  <Input
                    id="auth-token"
                    label="Reset Token"
                    placeholder="Paste reset token"
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    required
                  />
                  <KeyRound className="pointer-events-none absolute right-3.5 top-9 h-4 w-4 text-[var(--cw-text-secondary)]/60" />
                </div>
                <Input
                  id="auth-new-pw"
                  label="New Password"
                  type="password"
                  placeholder="At least 8 characters"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                  minLength={8}
                />
              </>
            )}

            <Button type="submit" className="w-full" size="lg" loading={loading} disabled={googleLoading}>
              {mode === "login" && "Sign In"}
              {mode === "register" && "Create Account"}
              {mode === "forgot" && "Send Reset Token"}
              {mode === "reset" && "Update Password"}
            </Button>
          </form>

          <div className="mt-6 flex flex-col gap-2 text-center text-xs text-[var(--cw-text-secondary)]">
            {mode === "login" && (
              <>
                <button onClick={() => setMode("forgot")} className="hover:text-[var(--cw-accent)] cursor-pointer">
                  Forgot your password?
                </button>
                <p>
                  Don&apos;t have an account?{" "}
                  <button onClick={() => { setError(null); setMode("register"); }} className="font-semibold text-[var(--cw-accent)] hover:underline cursor-pointer">
                    Sign up
                  </button>
                </p>
              </>
            )}
            {mode === "register" && (
              <p>
                Already have an account?{" "}
                <button onClick={() => { setError(null); setMode("login"); }} className="font-semibold text-[var(--cw-accent)] hover:underline cursor-pointer">
                  Sign in
                </button>
              </p>
            )}
            {(mode === "forgot" || mode === "reset") && (
              <p>
                Remembered it?{" "}
                <button onClick={() => { setError(null); setInfo(null); setMode("login"); }} className="font-semibold text-[var(--cw-accent)] hover:underline cursor-pointer">
                  Back to Sign In
                </button>
              </p>
            )}
          </div>

          <div className="mt-6 flex items-center justify-center gap-1.5 text-[10px] text-[var(--cw-text-secondary)]/80">
            <ShieldCheck className="h-3.5 w-3.5 text-[var(--cw-accent-2)]" />
            Protected with Argon2id hashing &amp; signed JWT sessions
          </div>
        </motion.div>
      </div>
    </div>
  );
}
