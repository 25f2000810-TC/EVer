import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Check, Loader2, Plus } from 'lucide-react';
import type { LatLng, VehicleCreateRequest } from '@/types/api';
import { FLEET_ROLE } from '@/types/enums';
import { useApp } from '@/app/providers';
import { PLACE_PRESETS } from '@/utils/places';
import { profileService } from '@/services/profileService';
import { vehicleService } from '@/services/vehicleService';
import { humanizeEnum } from '@/utils/format';
import { AppShell } from '@/components/layout/AppShell';
import { LocationPicker } from '@/components/route/LocationPicker';
import { VehicleFormModal } from '@/components/vehicles/VehicleFormModal';

const profileSchema = z.object({
  organization_name: z.string().trim().min(2, 'Enter fleet or organization name'),
  phone: z.string().optional(),
  city: z.string().trim().min(2, 'Enter operating city or region'),
  fleet_role: z.enum(FLEET_ROLE),
});

type ProfileValues = z.infer<typeof profileSchema>;

export function OnboardingPage() {
  const {
    user,
    vehicles,
    refreshVehicles,
    setProfileLocal,
    setUserLocal,
    showToast,
  } = useApp();
  const navigate = useNavigate();
  const [step, setStep] = useState<1 | 2>(1);
  const [depot, setDepot] = useState<LatLng>(PLACE_PRESETS[0]);
  const [modalOpen, setModalOpen] = useState(false);
  const [finishing, setFinishing] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ProfileValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      organization_name: '',
      phone: '',
      city: 'Jabalpur',
      fleet_role: 'fleet_manager',
    },
  });

  const handleSaveProfile = async (values: ProfileValues) => {
    const updated = await profileService.update({
      organization_name: values.organization_name,
      phone: values.phone?.trim() || null,
      city: values.city,
      fleet_role: values.fleet_role,
      depot,
      onboarding_completed: false,
    });
    setProfileLocal(updated);
    setStep(2);
    showToast('Profile saved. Now register your vehicles.', 'success');
  };

  const handleAddVehicle = async (payload: VehicleCreateRequest) => {
    await vehicleService.create(payload);
    await refreshVehicles();
    showToast(`Added ${payload.display_name}.`, 'success');
  };

  const handleFinish = async () => {
    setFinishing(true);
    try {
      const updated = await profileService.update({
        onboarding_completed: true,
      });
      setProfileLocal(updated);
      if (user) setUserLocal({ ...user, onboarding_completed: true });
      navigate('/overview', { replace: true });
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : 'Unable to finish onboarding.',
        'error',
      );
    } finally {
      setFinishing(false);
    }
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-2xl py-4">
        <div className="mb-6 flex items-center gap-3 text-xs font-medium">
          <span
            className={`flex items-center gap-2 ${
              step === 1 ? 'text-cyan-300' : 'text-emerald-300'
            }`}
          >
            <span className="flex h-6 w-6 items-center justify-center rounded-full border border-current font-mono">
              {step > 1 ? <Check className="h-3.5 w-3.5" /> : '1'}
            </span>
            Profile
          </span>
          <span className="h-px w-8 bg-slate-700" />
          <span
            className={`flex items-center gap-2 ${
              step === 2 ? 'text-cyan-300' : 'text-slate-500'
            }`}
          >
            <span className="flex h-6 w-6 items-center justify-center rounded-full border border-current font-mono">
              2
            </span>
            Add vehicles
          </span>
          <span className="h-px w-8 bg-slate-700" />
          <span className="text-slate-500">3. Dashboard</span>
        </div>

        {step === 1 ? (
          <form
            onSubmit={handleSubmit(handleSaveProfile)}
            className="space-y-4 rounded-2xl border border-slate-800 bg-[#0f172a] p-6"
          >
            <div>
              <h1 className="text-xl font-bold text-white">Complete your fleet profile</h1>
              <p className="mt-1 text-xs text-slate-400">
                Tell us about your operating base so EVer can set sensible defaults.
              </p>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">
                  Organization / fleet name *
                </label>
                <input
                  {...register('organization_name')}
                  placeholder="e.g. Narmada EV Logistics"
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
                />
                {errors.organization_name && (
                  <p className="mt-1 text-[11px] text-red-400">
                    {errors.organization_name.message}
                  </p>
                )}
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">
                  Fleet role *
                </label>
                <select
                  {...register('fleet_role')}
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
                >
                  {FLEET_ROLE.map((role) => (
                    <option key={role} value={role}>
                      {humanizeEnum(role)}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">
                  City / region *
                </label>
                <input
                  {...register('city')}
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
                />
                {errors.city && (
                  <p className="mt-1 text-[11px] text-red-400">
                    {errors.city.message}
                  </p>
                )}
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">
                  Phone (optional)
                </label>
                <input
                  {...register('phone')}
                  placeholder="+91 ..."
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
                />
              </div>
            </div>

            <LocationPicker
              idPrefix="onboarding-depot"
              label="Default depot (optional)"
              value={depot}
              onChange={setDepot}
            />

            <div className="flex justify-end pt-2">
              <button
                type="submit"
                disabled={isSubmitting}
                className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-5 py-2.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
              >
                {isSubmitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Save &amp; continue
              </button>
            </div>
          </form>
        ) : (
          <div className="space-y-4 rounded-2xl border border-slate-800 bg-[#0f172a] p-6">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h1 className="text-xl font-bold text-white">Register your vehicles</h1>
                <p className="mt-1 text-xs text-slate-400">
                  Add one or more electric two-wheelers or four-wheelers. You can always edit them later.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setModalOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3.5 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25"
              >
                <Plus className="h-3.5 w-3.5" />
                Add vehicle
              </button>
            </div>

            {vehicles.length === 0 ? (
              <p className="rounded-xl border border-dashed border-slate-700 py-8 text-center text-xs text-slate-400">
                No vehicles added yet. Click <strong>Add vehicle</strong> to register your first EV.
              </p>
            ) : (
              <ul className="divide-y divide-slate-800 rounded-xl border border-slate-800 bg-[#0b1322]">
                {vehicles.map((v) => (
                  <li
                    key={v.id}
                    className="flex items-center justify-between px-4 py-3 text-xs"
                  >
                    <div>
                      <p className="font-semibold text-white">{v.display_name}</p>
                      <p className="text-slate-400">
                        {v.category === 'two_wheeler' ? '2W' : '4W'} ·{' '}
                        {v.battery_capacity_kwh} kWh · {v.payload_capacity_kg} kg
                      </p>
                    </div>
                    <span className="font-mono text-cyan-300">
                      SoC {v.current_soc_percent}%
                    </span>
                  </li>
                ))}
              </ul>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 pt-4">
              <button
                type="button"
                onClick={() => setModalOpen(true)}
                className="rounded-lg border border-slate-700 px-4 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
              >
                Add another vehicle
              </button>
              <button
                type="button"
                disabled={finishing}
                onClick={() => void handleFinish()}
                className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-5 py-2.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
              >
                {finishing && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Continue to dashboard
              </button>
            </div>
          </div>
        )}
      </div>

      <VehicleFormModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onSubmit={handleAddVehicle}
        title="Add fleet vehicle"
      />
    </AppShell>
  );
}

