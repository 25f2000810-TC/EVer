import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { X } from 'lucide-react';
import type { CatalogVehicle, Vehicle, VehicleCreateRequest } from '@/types/api';
import {
  CHARGING_METHOD,
  CONNECTOR_TYPE,
  DATA_QUALITY,
  VEHICLE_AVAILABILITY,
  VEHICLE_CATEGORY,
  VEHICLE_SUBTYPE,
} from '@/types/enums';
import { advisorService } from '@/services/advisorService';
import { ApiError } from '@/services/apiClient';
import { humanizeEnum } from '@/utils/format';

const requiredPositive = (label: string) =>
  z
    .string()
    .trim()
    .min(1, `${label} is required`)
    .refine((v) => !Number.isNaN(Number(v)) && Number(v) > 0, {
      message: `${label} must be greater than 0`,
    });

const requiredPercent = (label: string) =>
  z
    .string()
    .trim()
    .min(1, `${label} is required`)
    .refine(
      (v) => !Number.isNaN(Number(v)) && Number(v) >= 0 && Number(v) <= 100,
      { message: `${label} must be between 0 and 100` },
    );

const optionalPositive = (label: string) =>
  z
    .string()
    .trim()
    .refine((v) => v === '' || (!Number.isNaN(Number(v)) && Number(v) > 0), {
      message: `${label} must be positive`,
    });

const optionalPercent = (label: string) =>
  z
    .string()
    .trim()
    .refine(
      (v) =>
        v === '' ||
        (!Number.isNaN(Number(v)) && Number(v) >= 0 && Number(v) <= 100),
      { message: `${label} must be between 0 and 100` },
    );

const vehicleSchema = z.object({
  display_name: z.string().trim().min(2, 'Enter a display name'),
  registration_no: z.string().optional(),
  manufacturer: z.string().optional(),
  model: z.string().optional(),
  category: z.enum(VEHICLE_CATEGORY),
  subtype: z.enum(VEHICLE_SUBTYPE),
  battery_capacity_kwh: requiredPositive('Battery capacity'),
  current_soc_percent: requiredPercent('SoC'),
  soh_percent: optionalPercent('SoH'),
  range_km: optionalPositive('Range'),
  consumption_kwh_per_km: optionalPositive('Consumption'),
  payload_capacity_kg: requiredPositive('Payload capacity'),
  charging_method: z.enum(CHARGING_METHOD),
  connector_type: z.string().optional(),
  charging_power_kw: optionalPositive('Power'),
  swap_compatible: z.boolean(),
  swap_network: z.string().optional(),
  availability: z.enum(VEHICLE_AVAILABILITY),
  data_quality: z.enum(DATA_QUALITY),
});

type VehicleFormValues = z.infer<typeof vehicleSchema>;

export function VehicleFormModal({
  open,
  initial,
  onClose,
  onSubmit,
  title,
  catalogVehicleId,
  catalogPreset,
}: {
  open: boolean;
  initial?: Vehicle | null;
  onClose: () => void;
  onSubmit: (payload: VehicleCreateRequest) => Promise<void>;
  title?: string;
  catalogVehicleId?: string | null;
  catalogPreset?: CatalogVehicle | null;
}) {
  const [catalog, setCatalog] = useState<CatalogVehicle[]>([]);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [selectedCatalogId, setSelectedCatalogId] = useState<string | null>(null);
  const [catalogSearch, setCatalogSearch] = useState('');
  const [catalogCategory, setCatalogCategory] = useState('');

  const {
    register,
    handleSubmit,
    reset,
    setError,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<VehicleFormValues>({
    resolver: zodResolver(vehicleSchema),
    defaultValues: {
      display_name: '',
      registration_no: '',
      manufacturer: '',
      model: '',
      category: 'two_wheeler',
      subtype: 'scooter',
      battery_capacity_kwh: '',
      current_soc_percent: '',
      soh_percent: '',
      range_km: '',
      consumption_kwh_per_km: '',
      payload_capacity_kg: '',
      charging_method: 'other',
      connector_type: '',
      charging_power_kw: '',
      swap_compatible: false,
      swap_network: '',
      availability: 'available',
      data_quality: 'user_provided',
    },
  });

  const swapCompatible = watch('swap_compatible');

  useEffect(() => {
    if (!open) return;
    setSubmitError(null);
    if (initial) {
      setSelectedCatalogId(initial.catalog_id);
      reset({
        display_name: initial.display_name,
        registration_no: initial.registration_no ?? '',
        manufacturer: initial.manufacturer ?? '',
        model: initial.model ?? '',
        category: initial.category,
        subtype: initial.subtype ?? 'other',
        battery_capacity_kwh: String(initial.battery_capacity_kwh),
        current_soc_percent: String(initial.current_soc_percent),
        soh_percent: initial.soh_percent !== null ? String(initial.soh_percent) : '',
        range_km: initial.range_km !== null ? String(initial.range_km) : '',
        consumption_kwh_per_km:
          initial.consumption_kwh_per_km !== null
            ? String(initial.consumption_kwh_per_km)
            : '',
        payload_capacity_kg: String(initial.payload_capacity_kg),
        charging_method: initial.charging_method ?? 'plug_in',
        connector_type: initial.connector_type ?? 'unknown',
        charging_power_kw:
          initial.charging_power_kw !== null
            ? String(initial.charging_power_kw)
            : '',
        swap_compatible: initial.swap_compatible,
        swap_network: initial.swap_network ?? '',
        availability: initial.availability,
        data_quality: initial.data_quality,
      });
    } else {
      setSelectedCatalogId(null);
      reset({
        display_name: '',
        registration_no: '',
        manufacturer: '',
        model: '',
        category: 'two_wheeler',
        subtype: 'scooter',
        battery_capacity_kwh: '',
        current_soc_percent: '',
        soh_percent: '',
        range_km: '',
        consumption_kwh_per_km: '',
        payload_capacity_kg: '',
        charging_method: 'other',
        connector_type: '',
        charging_power_kw: '',
        swap_compatible: false,
        swap_network: '',
        availability: 'available',
        data_quality: 'user_provided',
      });
    }
    advisorService
      .catalog()
      .then((res) => { const options = catalogPreset && !res.items.some(c => c.id === catalogPreset.id) ? [catalogPreset, ...res.items] : res.items; setCatalog(options); if (catalogVehicleId) applyCatalogPreset(catalogVehicleId, options); })
      .catch(() => setCatalog([]));
  }, [open, initial, reset, catalogVehicleId, catalogPreset]);

  if (!open) return null;

  const applyCatalogPreset = (catalogId: string, sourceCatalog = catalog) => {
    const item = sourceCatalog.find((c) => c.id === catalogId);
    if (!item) return;
    setSelectedCatalogId(item.id);
    setValue('display_name', `${item.model}${item.variant ? ` ${item.variant}` : ''}`);
    setValue('manufacturer', item.manufacturer);
    setValue('model', item.model);
    setValue('category', item.category);
    setValue('subtype', item.subtype ?? 'other');
    setValue('battery_capacity_kwh', String(item.battery_capacity_kwh));
    setValue(
      'range_km',
      item.certified_range_km !== null ? String(item.certified_range_km) : '',
    );
    setValue(
      'consumption_kwh_per_km',
      item.consumption_kwh_per_km !== null
        ? String(item.consumption_kwh_per_km)
        : '',
    );
    setValue('payload_capacity_kg', item.payload_capacity_kg == null ? '' : String(item.payload_capacity_kg));
    setValue('charging_method', item.charging_method ?? 'other');
    setValue('connector_type', item.connector_type ?? 'unknown');
    setValue(
      'charging_power_kw',
      item.charging_power_kw !== null ? String(item.charging_power_kw) : '',
    );
    setValue('swap_compatible', item.charging_method === 'swap');
    setValue('data_quality', item.verified ? 'verified' : 'estimated');
    setValue('current_soc_percent', '');
    setValue('soh_percent', '');
  };

  const handleValidSubmit = async (values: VehicleFormValues) => {
    setSubmitError(null);
    const payload: VehicleCreateRequest = {
      display_name: values.display_name,
      registration_no: values.registration_no?.trim() || null,
      manufacturer: values.manufacturer?.trim() || null,
      model: values.model?.trim() || null,
      category: values.category,
      subtype: values.subtype,
      battery_capacity_kwh: Number(values.battery_capacity_kwh),
      current_soc_percent: Number(values.current_soc_percent),
      soh_percent: values.soh_percent === '' ? null : Number(values.soh_percent),
      range_km: values.range_km === '' ? null : Number(values.range_km),
      consumption_kwh_per_km:
        values.consumption_kwh_per_km === ''
          ? null
          : Number(values.consumption_kwh_per_km),
      payload_capacity_kg: Number(values.payload_capacity_kg),
      charging_method: values.charging_method,
      connector_type: values.connector_type?.trim() || null,
      charging_power_kw:
        values.charging_power_kw === '' ? null : Number(values.charging_power_kw),
      swap_compatible: values.swap_compatible,
      swap_network: values.swap_compatible
        ? values.swap_network?.trim() || null
        : null,
      availability: values.availability,
      data_quality: values.data_quality,
      catalog_id: selectedCatalogId,
      source_url: selectedCatalogId ? catalog.find(c => c.id === selectedCatalogId)?.source_url ?? null : initial?.source_url ?? null,
      segment: selectedCatalogId ? catalog.find(c => c.id === selectedCatalogId)?.segment ?? null : null,
    };

    try {
      await onSubmit(payload);
      onClose();
    } catch (err) {
      if (err instanceof ApiError && err.fields) {
        Object.entries(err.fields).forEach(([field, msg]) => {
          setError(field as keyof VehicleFormValues, { message: msg });
        });
      }
      setSubmitError(
        err instanceof Error ? err.message : 'Unable to save vehicle.',
      );
    }
  };

  return (
    <div
      className="fixed inset-0 z-[1080] flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label={title ?? (initial ? 'Edit vehicle' : 'Add vehicle')}
    >
      <div className="flex max-h-[92vh] w-full max-w-2xl flex-col rounded-xl border border-slate-700 bg-[#0f172a] shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <h2 className="text-base font-semibold text-white">
            {title ?? (initial ? 'Edit vehicle' : 'Add vehicle')}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form
          onSubmit={handleSubmit(handleValidSubmit)}
          className="flex-1 space-y-4 overflow-y-auto px-5 py-4"
        >
          {!initial && catalog.length > 0 && (
            <div className="rounded-lg border border-slate-800 bg-[#0b1322] p-3">
              <label className="mb-1.5 block text-xs font-medium text-slate-300">Choose from catalog</label>
              <div className="mb-2 grid grid-cols-1 gap-2 sm:grid-cols-2"><input value={catalogSearch} onChange={e => setCatalogSearch(e.target.value)} placeholder="Search manufacturer or model" className="w-full rounded-lg border border-slate-700 bg-[#0f172a] px-3 py-2 text-xs text-white"/><select value={catalogCategory} onChange={e=>setCatalogCategory(e.target.value)} className="w-full rounded-lg border border-slate-700 bg-[#0f172a] px-3 py-2 text-xs text-white"><option value="">All categories</option>{VEHICLE_CATEGORY.map(c=><option key={c} value={c}>{humanizeEnum(c)}</option>)}</select></div>
              <select
                defaultValue=""
                onChange={(e) => {
                  if (e.target.value) applyCatalogPreset(e.target.value);
                }}
                className="w-full rounded-lg border border-slate-700 bg-[#0f172a] px-3 py-2 text-xs text-slate-100"
              >
                <option value="">Choose a catalog preset...</option>
                {catalog.filter(c => `${c.manufacturer} ${c.model} ${c.variant ?? ''}`.toLowerCase().includes(catalogSearch.toLowerCase()) && (!catalogCategory || c.category === catalogCategory)).map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.manufacturer} {c.model} {c.variant ?? ''} ({c.battery_capacity_kwh} kWh ·{' '}
                    {c.certified_range_km !== null
                      ? `${c.certified_range_km} km certified`
                      : 'range unknown'}
                    )
                  </option>
                ))}
              </select>
              <p className="mt-1.5 text-[11px] text-slate-400">
                Note: catalog range figures are <strong>certified</strong> test
                values, not real-world fleet range.
              </p>
            </div>
          )}

          {submitError && (
            <div
              role="alert"
              className="rounded-lg border border-red-500/40 bg-red-950/30 px-3 py-2 text-xs text-red-200"
            >
              {submitError}
            </div>
          )}

          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Display name *
              </label>
              <input
                {...register('display_name')}
                placeholder="e.g. EV-06 Depot Scooter"
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
              />
              {errors.display_name && (
                <p className="mt-1 text-[11px] text-red-400">
                  {errors.display_name.message}
                </p>
              )}
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Registration number
              </label>
              <input
                {...register('registration_no')}
                placeholder="Optional"
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Manufacturer
              </label>
              <input
                {...register('manufacturer')}
                placeholder="Optional"
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Model
              </label>
              <input
                {...register('model')}
                placeholder="Optional"
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Category *
              </label>
              <select
                {...register('category')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
              >
                {VEHICLE_CATEGORY.map((c) => (
                  <option key={c} value={c}>
                    {c === 'two_wheeler' ? 'Electric Two-Wheeler' : c === 'three_wheeler' ? 'Electric Three-Wheeler' : c === 'four_wheeler' ? 'Electric Four-Wheeler' : humanizeEnum(c)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Subtype *
              </label>
              <select
                {...register('subtype')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
              >
                {VEHICLE_SUBTYPE.map((s) => (
                  <option key={s} value={s}>
                    {humanizeEnum(s)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Battery capacity (kWh) *
              </label>
              <input
                type="number"
                step="0.1"
                {...register('battery_capacity_kwh')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 font-mono text-sm text-white"
              />
              {errors.battery_capacity_kwh && (
                <p className="mt-1 text-[11px] text-red-400">
                  {errors.battery_capacity_kwh.message}
                </p>
              )}
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Payload capacity (kg) *
              </label>
              <input
                type="number"
                step="1"
                {...register('payload_capacity_kg')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 font-mono text-sm text-white"
              />
              {errors.payload_capacity_kg && (
                <p className="mt-1 text-[11px] text-red-400">
                  {errors.payload_capacity_kg.message}
                </p>
              )}
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Your actual battery state · SoC (%) *
              </label>
              <input
                type="number"
                step="1"
                min="0"
                max="100"
                {...register('current_soc_percent')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 font-mono text-sm text-white"
              />
              {errors.current_soc_percent && (
                <p className="mt-1 text-[11px] text-red-400">
                  {errors.current_soc_percent.message}
                </p>
              )}
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Your actual battery state · SoH (%)
              </label>
              <input
                type="number"
                step="1"
                min="0"
                max="100"
                placeholder="Unknown if blank"
                {...register('soh_percent')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 font-mono text-sm text-white"
              />
              {errors.soh_percent && (
                <p className="mt-1 text-[11px] text-red-400">
                  {errors.soh_percent.message}
                </p>
              )}
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Estimated range (km)
              </label>
              <input
                type="number"
                step="1"
                placeholder="Unknown if blank"
                {...register('range_km')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 font-mono text-sm text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Consumption (kWh/km)
              </label>
              <input
                type="number"
                step="0.001"
                placeholder="Unknown if blank"
                {...register('consumption_kwh_per_km')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 font-mono text-sm text-white"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Charging method
              </label>
              <select
                {...register('charging_method')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
              >
                {CHARGING_METHOD.map((m) => (
                  <option key={m} value={m}>
                    {humanizeEnum(m)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Connector type
              </label>
              <select
                {...register('connector_type')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
              >
                {CONNECTOR_TYPE.map((c) => (
                  <option key={c} value={c}>
                    {humanizeEnum(c)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Max charging power (kW)
              </label>
              <input
                type="number"
                step="0.1"
                placeholder="Unknown if blank"
                {...register('charging_power_kw')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 font-mono text-sm text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Availability
              </label>
              <select
                {...register('availability')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
              >
                {VEHICLE_AVAILABILITY.map((a) => (
                  <option key={a} value={a}>
                    {humanizeEnum(a)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">
                Data quality
              </label>
              <select
                {...register('data_quality')}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
              >
                {DATA_QUALITY.map((q) => (
                  <option key={q} value={q}>
                    {humanizeEnum(q)}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex items-end pb-2">
              <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-200">
                <input
                  type="checkbox"
                  {...register('swap_compatible')}
                  className="h-4 w-4 rounded border-slate-600 accent-cyan-500"
                />
                Battery swap compatible
              </label>
            </div>

            {swapCompatible && (
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium text-slate-300">
                  Swap network
                </label>
                <input
                  {...register('swap_network')}
                  placeholder="e.g. Battery swap network"
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-sm text-white"
                />
              </div>
            )}
          </div>

          <div className="flex items-center justify-end gap-2.5 border-t border-slate-800 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-700 px-4 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
            >
              {isSubmitting
                ? 'Saving...'
                : initial
                  ? 'Save changes'
                  : 'Add vehicle'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
