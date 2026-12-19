import { Navigate, Route, Routes } from 'react-router-dom';
import type { ReactNode } from 'react';
import { useApp } from '@/app/providers';
import { LoadingState } from '@/components/common/StateViews';
import { LandingPage } from '@/pages/LandingPage';
import { LoginPage } from '@/pages/LoginPage';
import { SignupPage } from '@/pages/SignupPage';
import { OnboardingPage } from '@/pages/OnboardingPage';
import { DashboardPage } from '@/pages/DashboardPage';
import { FleetOptimizerPage } from '@/pages/FleetOptimizerPage';
import { BatteryAdvisorPage } from '@/pages/BatteryAdvisorPage';
import { FleetOverviewPage } from '@/pages/FleetOverviewPage';
import { ChargingPlannerPage } from '@/pages/ChargingPlannerPage';
import { EcosystemPage } from '@/pages/EcosystemPage';

function RequireAuth({
  children,
  allowIncompleteOnboarding = false,
}: {
  children: ReactNode;
  allowIncompleteOnboarding?: boolean;
}) {
  const { user, authLoading } = useApp();

  if (authLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#080e1a]">
        <LoadingState label="Initializing EVer..." />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (!allowIncompleteOnboarding && !user.onboarding_completed) {
    return <Navigate to="/onboarding" replace />;
  }

  return <>{children}</>;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/signup" element={<SignupPage />} />
      <Route
        path="/onboarding"
        element={
          <RequireAuth allowIncompleteOnboarding>
            <OnboardingPage />
          </RequireAuth>
        }
      />
      <Route
        path="/overview"
        element={
          <RequireAuth>
            <FleetOverviewPage />
          </RequireAuth>
        }
      />
      <Route path="/dashboard" element={<Navigate to="/route-planner" replace />} />
      <Route
        path="/route-planner"
        element={<RequireAuth><DashboardPage /></RequireAuth>}
      />
      <Route
        path="/fleet-optimizer"
        element={
          <RequireAuth>
            <FleetOptimizerPage />
          </RequireAuth>
        }
      />
      <Route
        path="/battery-advisor"
        element={
          <RequireAuth>
            <BatteryAdvisorPage />
          </RequireAuth>
        }
      />
      <Route path="/charging" element={<RequireAuth><ChargingPlannerPage /></RequireAuth>} />
      <Route path="/ecosystem" element={<RequireAuth><EcosystemPage /></RequireAuth>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
