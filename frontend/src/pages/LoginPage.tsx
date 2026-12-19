import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Eye, EyeOff, Loader2 } from 'lucide-react';
import { useApp } from '@/app/providers';
import { TopNav } from '@/components/layout/TopNav';

const loginSchema = z.object({
  email: z.string().trim().email('Enter a valid email address'),
  password: z.string().min(6, 'Password must be at least 6 characters'),
});

type LoginValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { login } = useApp();
  const navigate = useNavigate();
  const [showPw, setShowPw] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  });

  const onSubmit = async (values: LoginValues) => {
    setFormError(null);
    try {
      const user = await login(values.email, values.password);
      navigate(user.onboarding_completed ? '/overview' : '/onboarding', {
        replace: true,
      });
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : 'Sign in failed. Please try again.',
      );
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-[#080e1a] text-slate-100">
      <TopNav variant="public" />
      <main className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center px-4 py-12">
        <div className="rounded-2xl border border-slate-800 bg-[#0f172a] p-6 sm:p-7">
          <div className="mb-5 flex items-start justify-between gap-2">
            <div>
              <h1 className="text-xl font-bold text-white">Sign in to EVer</h1>
              <p className="mt-1 text-xs text-slate-400">
                Access your fleet garage and route optimizer
              </p>
            </div>
          </div>

          {formError && (
            <div
              role="alert"
              className="mb-4 rounded-lg border border-red-500/40 bg-red-950/30 px-3 py-2 text-xs text-red-200"
            >
              {formError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label
                htmlFor="login-email"
                className="mb-1 block text-xs font-medium text-slate-300"
              >
                Email
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                placeholder="you@company.com"
                {...register('email')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2.5 text-sm text-white placeholder:text-slate-500"
              />
              {errors.email && (
                <p className="mt-1 text-[11px] text-red-400">
                  {errors.email.message}
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="mb-1 block text-xs font-medium text-slate-300"
              >
                Password
              </label>
              <div className="relative">
                <input
                  id="login-password"
                  type={showPw ? 'text' : 'password'}
                  autoComplete="current-password"
                  placeholder="••••••••"
                  {...register('password')}
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] py-2.5 pl-3 pr-10 text-sm text-white placeholder:text-slate-500"
                />
                <button
                  type="button"
                  onClick={() => setShowPw((v) => !v)}
                  aria-label={showPw ? 'Hide password' : 'Show password'}
                  className="absolute right-2.5 top-2.5 text-slate-400 hover:text-slate-200"
                >
                  {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              {errors.password && (
                <p className="mt-1 text-[11px] text-red-400">
                  {errors.password.message}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition-colors hover:bg-cyan-400 disabled:opacity-50"
            >
              {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
              Sign in
            </button>
          </form>

          <p className="mt-5 text-center text-xs text-slate-400">
            Forgot password? Contact your fleet administrator.
          </p>
          <p className="mt-2 text-center text-xs text-slate-400">
            New to EVer?{' '}
            <Link to="/signup" className="font-medium text-cyan-300 hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}

