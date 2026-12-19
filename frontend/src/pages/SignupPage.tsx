import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Eye, EyeOff, Loader2 } from 'lucide-react';
import { useApp } from '@/app/providers';
import { TopNav } from '@/components/layout/TopNav';
import { DemoDataBadge } from '@/components/common/Badges';

const signupSchema = z
  .object({
    full_name: z.string().trim().min(2, 'Enter your full name'),
    email: z.string().trim().email('Enter a valid email address'),
    password: z.string().min(6, 'Password must be at least 6 characters'),
    confirm_password: z.string().min(6, 'Confirm your password'),
  })
  .refine((data) => data.password === data.confirm_password, {
    message: 'Passwords do not match',
    path: ['confirm_password'],
  });

type SignupValues = z.infer<typeof signupSchema>;

export function SignupPage() {
  const { register: registerUser, login, runtime } = useApp();
  const navigate = useNavigate();
  const [showPw, setShowPw] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<SignupValues>({
    resolver: zodResolver(signupSchema),
    defaultValues: {
      full_name: '',
      email: '',
      password: '',
      confirm_password: '',
    },
  });

  const onSubmit = async (values: SignupValues) => {
    setFormError(null);
    try {
      await registerUser(values.full_name, values.email, values.password);
      navigate('/onboarding', { replace: true });
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : 'Unable to create account.',
      );
    }
  };

  const handleDemo = async () => {
    setFormError(null);
    try {
      const user = await login('demo@ever.app', 'demo1234');
      navigate(user.onboarding_completed ? '/overview' : '/onboarding', {
        replace: true,
      });
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Demo login failed.');
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-[#080e1a] text-slate-100">
      <TopNav variant="public" />
      <main className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center px-4 py-12">
        <div className="rounded-2xl border border-slate-800 bg-[#0f172a] p-6 sm:p-7">
          <div className="mb-5 flex items-start justify-between gap-2">
            <div>
              <h1 className="text-xl font-bold text-white">Create account</h1>
              <p className="mt-1 text-xs text-slate-400">
                Set up your fleet profile and register EVs
              </p>
            </div>
            <DemoDataBadge source={runtime.useMocks ? 'demo' : 'live'} compact />
          </div>

          <div className="mb-5 rounded-lg border border-amber-500/30 bg-amber-950/20 px-3 py-2 text-[11px] text-amber-200">
            <strong>Demo-grade authentication:</strong> prototype account flow scoped to this session.
          </div>

          {formError && (
            <div
              role="alert"
              className="mb-4 rounded-lg border border-red-500/40 bg-red-950/30 px-3 py-2 text-xs text-red-200"
            >
              {formError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-3.5">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Full name
              </label>
              <input
                {...register('full_name')}
                placeholder="Your name"
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2.5 text-sm text-white"
              />
              {errors.full_name && (
                <p className="mt-1 text-[11px] text-red-400">
                  {errors.full_name.message}
                </p>
              )}
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Email
              </label>
              <input
                type="email"
                {...register('email')}
                placeholder="you@fleet.example"
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2.5 text-sm text-white"
              />
              {errors.email && (
                <p className="mt-1 text-[11px] text-red-400">
                  {errors.email.message}
                </p>
              )}
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Password
              </label>
              <div className="relative">
                <input
                  type={showPw ? 'text' : 'password'}
                  {...register('password')}
                  placeholder="At least 6 characters"
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] py-2.5 pl-3 pr-10 text-sm text-white"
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

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Confirm password
              </label>
              <input
                type={showPw ? 'text' : 'password'}
                {...register('confirm_password')}
                placeholder="Re-enter password"
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2.5 text-sm text-white"
              />
              {errors.confirm_password && (
                <p className="mt-1 text-[11px] text-red-400">
                  {errors.confirm_password.message}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="mt-1 flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
            >
              {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
              Create account &amp; continue
            </button>
          </form>

          <button
            type="button"
            onClick={() => void handleDemo()}
            className="mt-3 w-full rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/20"
          >
            Use demo account instead
          </button>

          <p className="mt-5 text-center text-xs text-slate-400">
            Already registered?{' '}
            <Link to="/login" className="font-medium text-cyan-300 hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}

