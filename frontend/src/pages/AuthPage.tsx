import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowRight, CheckCircle2, Shield, Sparkles } from "lucide-react";

import { SploraLogo } from "@/components/brand/SploraLogo";
import { Button, Card, ErrorBanner, Input } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { AuthUser, useAuthStore } from "@/stores/authStore";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(8, "Password must be at least 8 characters"),
});

const registerSchema = loginSchema.extend({
  full_name: z.string().min(2, "Full name is required"),
});

type RegisterForm = z.infer<typeof registerSchema>;

export function AuthPage() {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();
  const setSession = useAuthStore((s) => s.setSession);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({
    resolver: zodResolver(mode === "register" ? registerSchema : loginSchema) as any,
  });

  const onSubmit = async (values: RegisterForm) => {
    setError(null);
    try {
      const endpoint = mode === "login" ? "/auth/login" : "/auth/register";
      const payload =
        mode === "login"
          ? { email: values.email, password: values.password }
          : values;
      const res = await apiFetch<{ access_token: string; user: AuthUser }>(endpoint, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setSession(res.access_token, res.user);
      navigate("/dashboard");
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    }
  };

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-bg">
      {/* Left Brand Editorial Panel */}
      <div className="lg:col-span-6 bg-surface border-b lg:border-b-0 lg:border-r border-border p-8 md:p-14 flex flex-col justify-between splora-grid-bg relative overflow-hidden">
        <SploraLogo />

        <div className="my-10 max-w-lg space-y-6 relative z-10">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-lavender text-indigo text-xs font-semibold">
            <Sparkles className="w-3.5 h-3.5" />
            100% Open-Source SEO Intelligence
          </div>
          <h1 className="font-display text-3xl md:text-4xl font-extrabold text-ink leading-[1.15]">
            Technical SEO clarity, without fabricated metrics.
          </h1>
          <p className="text-sm md:text-base text-muted leading-relaxed">
            Splora360 crawls live websites with Scrapy, BeautifulSoup, and Playwright, evaluates 47 deterministic audit rules, and scores every pillar transparently.
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
            {[
              "47 Technical & On-Page Rules",
              "Real-time Persistent Crawls",
              "Argon2id + JWT Security",
              "Local Ollama AI Optional",
            ].map((item) => (
              <div key={item} className="flex items-center gap-2 text-xs font-medium text-ink">
                <CheckCircle2 className="w-4 h-4 text-indigo shrink-0" />
                <span>{item}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs text-muted">
          <Shield className="w-4 h-4 text-indigo" />
          <span>SSRF-protected crawler · Zero paid APIs required</span>
        </div>
      </div>

      {/* Right Auth Card */}
      <div className="lg:col-span-6 flex items-center justify-center p-6 md:p-12">
        <Card className="w-full max-w-md p-7 md:p-8">
          <div className="mb-6">
            <h2 className="font-display text-2xl font-bold text-ink">
              {mode === "login" ? "Welcome back" : "Create your workspace"}
            </h2>
            <p className="text-xs text-muted mt-1">
              {mode === "login"
                ? "Sign in to access your SEO projects and crawls."
                : "The first account created automatically receives Admin privileges."}
            </p>
          </div>

          <div className="grid grid-cols-2 gap-1 p-1 rounded-xl bg-surface-muted border border-border mb-6">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError(null);
              }}
              className={`py-1.5 text-xs font-semibold rounded-lg transition ${
                mode === "login" ? "bg-surface text-indigo shadow-sm" : "text-muted"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError(null);
              }}
              className={`py-1.5 text-xs font-semibold rounded-lg transition ${
                mode === "register" ? "bg-surface text-indigo shadow-sm" : "text-muted"
              }`}
            >
              Create Account
            </button>
          </div>

          {error && (
            <div className="mb-4">
              <ErrorBanner message={error} />
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="block text-xs font-semibold text-ink mb-1.5">Full Name</label>
                <Input placeholder="Ada Lovelace" {...register("full_name")} />
                {errors.full_name && (
                  <p className="text-[11px] text-error mt-1">{errors.full_name.message}</p>
                )}
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-ink mb-1.5">Email Address</label>
              <Input type="email" placeholder="you@company.com" {...register("email")} />
              {errors.email && (
                <p className="text-[11px] text-error mt-1">{errors.email.message}</p>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold text-ink mb-1.5">Password</label>
              <Input type="password" placeholder="Minimum 8 characters" {...register("password")} />
              {errors.password && (
                <p className="text-[11px] text-error mt-1">{errors.password.message}</p>
              )}
            </div>

            <Button type="submit" size="lg" className="w-full" disabled={isSubmitting}>
              {isSubmitting
                ? "Authenticating..."
                : mode === "login"
                ? "Sign In to Splora360"
                : "Create Workspace"}
              <ArrowRight className="w-4 h-4" />
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
}
