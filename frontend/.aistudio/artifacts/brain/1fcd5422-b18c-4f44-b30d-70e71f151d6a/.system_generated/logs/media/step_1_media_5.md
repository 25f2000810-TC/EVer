# EVision 2.0 --- Frontend Implementation Plan (5-Hour Sprint)

## 1. Objective and scope

Build a polished, responsive frontend for **EVision 2.0**, a
battery-life-aware EV fleet and route optimization prototype. The
frontend should make the product understandable in seconds, guide a new
user through onboarding, let a user register multiple EVs, and present
an explainable route-and-vehicle recommendation.

**Hard time limit:** 5 hours for frontend implementation.

**Frontend deliverable at the end of hour 5:** - A 3--4 second branded
intro animation with a reliable skip/reduced-motion path. - A project
landing page explaining the problem, solution, USP, business relevance
and scalability. - Login and sign-up screens with validation and clear
demo/auth states. - New-user profile onboarding and multi-vehicle
registration/management. - A main dashboard with an interactive vehicle
garage, route inputs, map, charging stations, route metrics and ranked
vehicle suitability. - Responsive layout, seeded demo data and graceful
fallbacks if backend or map services are unavailable.

### Important scope decision

Do not build a full commercial authentication system, real-time
telematics platform, photorealistic 3D vehicle configurator, or
production-grade map-routing engine in this five-hour frontend sprint.
Use the backend team's authentication/API if it is ready. Otherwise
implement a clearly labelled **demo authentication flow** with local
session state and seeded data; never present local-only authentication
as secure production authentication.

The frontend displays optimizer results returned by the backend. It must
not invent route distances, charging availability, battery degradation,
or optimization scores. If the backend is not ready, use clearly
labelled sample/demo results.

------------------------------------------------------------------------

## 2. Recommended technology stack

  -----------------------------------------------------------------------
  Area                    Technology              Why
  ----------------------- ----------------------- -----------------------
  App framework           React + TypeScript +    Fast setup, component
                          Vite                    reuse, type safety

  Styling                 Tailwind CSS            Rapid, consistent UI
                                                  construction

  UI primitives           shadcn/ui (only if      Avoid spending time
                          already configured) or  configuring a large
                          simple custom           component library
                          components              

  Icons                   lucide-react            Consistent lightweight
                                                  icons

  Routing                 React Router            Landing, auth,
                                                  onboarding and
                                                  dashboard routes

  Forms                   React Hook Form + Zod   Fast form handling and
                                                  validation

  API calls               fetch or Axios          Connect to FastAPI
                                                  endpoints

  Server state            TanStack Query          Loading, caching and
                          (optional; only if      refetching
                          already familiar)       

  Maps                    Leaflet +               Fast, free-to-start
                          react-leaflet +         route and station map
                          OpenStreetMap tiles     

  Charts                  Recharts (optional)     Compact fleet/energy
                                                  analytics

  Motion                  CSS keyframes; Framer   Lightweight intro and
                          Motion only if already  transitions
                          installed               

  3D vehicle display      CSS vehicle cards / SVG Protect the five-hour
                          illustrations first;    deadline
                          React Three Fiber only  
                          if assets and setup     
                          already exist           

  Persistence             Backend API;            Keeps demo usable when
                          localStorage only for   API is unavailable
                          demo session and        
                          temporary draft state   

  Build/run               npm + Vite              Fast development and
                                                  preview
  -----------------------------------------------------------------------

**Install only what is needed.** If the repository is already created,
do not replace its configuration or spend time upgrading packages during
the sprint.

Suggested install if starting from a clean Vite React TypeScript
project:

``` bash
npm create vite@latest evision-frontend -- --template react-ts
cd evision-frontend
npm install
npm install react-router-dom lucide-react react-hook-form zod @hookform/resolvers
npm install leaflet react-leaflet
npm install -D tailwindcss postcss autoprefixer
```

Optional packages, only if time allows:

``` bash
npm install recharts
npm install framer-motion
```

Add Leaflet CSS in the application entry point:

``` ts
import "leaflet/dist/leaflet.css";
```

If Tailwind is not already configured, use the setup matching the
installed Tailwind version. Do not lose sprint time troubleshooting a
new styling setup: a small CSS design system is an acceptable fallback.

------------------------------------------------------------------------

## 3. Product flow and page architecture

``` text
/                 Branded intro → Landing page
/login            Sign in
/signup           Create account
/onboarding       Profile details → Vehicle registration
/dashboard        EVision fleet and route workspace
/vehicles         Optional full vehicle management view
```

### First-visit flow

1.  Show the 3--4 second intro animation.
2.  Transition to the landing page.
3.  User selects **Get Started / Login**.
4.  New user signs up, completes profile and registers at least one
    vehicle.
5.  Returning user signs in.
6.  User reaches the dashboard.

### Returning-user flow

1.  Intro may be skipped or remembered as already seen for the current
    browser session.
2.  Landing page → Login.
3.  Successful authentication → Dashboard.

### Navigation rules

-   Protect `/dashboard` and `/vehicles` behind the frontend auth state.
-   If unauthenticated, redirect to `/login`.
-   If authenticated but onboarding is incomplete, redirect to
    `/onboarding`.
-   Provide a visible **Sign out** action.
-   Do not force the user to register a vehicle every time they log in.
-   A user may own multiple vehicles. Vehicle addition, editing, viewing
    and removal must be available after onboarding from the dashboard.

------------------------------------------------------------------------

## 4. Visual direction and design system

**Design goal:** premium, futuristic fleet-operations software---not a
gaming interface.

### Suggested visual language

-   Background: deep navy / charcoal or very light neutral, but maintain
    strong text contrast.
-   Accent: electric cyan or teal for charging, active routes and
    primary actions.
-   Secondary accent: restrained green for healthy/available states and
    amber for warnings.
-   Cards: clean surfaces, subtle borders, modest shadows and consistent
    corner radius.
-   Typography: Inter, Geist or system sans-serif.
-   Use generous spacing, concise labels and consistent alignment.
-   Use gradients sparingly. Do not make every card glow.
-   Keep the dashboard information-dense but readable.

### Core reusable components

-   `AppShell` --- page frame and navigation.
-   `TopNav` --- logo, navigation, profile menu.
-   `PrimaryButton`, `SecondaryButton`, `IconButton`.
-   `StatCard` --- fleet count, available vehicles, average SoC/SoH,
    deliveries.
-   `VehicleCard` --- vehicle illustration, model, category, SoC, SoH
    and availability.
-   `VehicleDetailPanel` --- selected vehicle specifications.
-   `FormField` --- label, input, help text and validation message.
-   `RouteInputPanel` --- origin, destination, payload and route action.
-   `RouteMap` --- route geometry and charging-station markers.
-   `RouteSummary` --- distance, ETA, energy, charging and reserve
    details.
-   `VehicleRanking` --- ranked suitability results with score
    explanations.
-   `StatusBadge` --- Available, In Use, Charging, Maintenance, Data
    unavailable.
-   `EmptyState`, `LoadingState`, `ErrorState`.

### Responsive behaviour

-   Desktop is the primary hackathon-demo target.
-   On wide screens, dashboard uses a two-column layout.
-   On tablets and phones, stack the garage, route form, map and result
    panels vertically.
-   Never make the map or vehicle cards overflow the viewport.
-   Ensure buttons and form controls remain usable on touch screens.

------------------------------------------------------------------------

## 5. Screen-by-screen specification

## Screen A --- Intro animation (3--4 seconds maximum)

### Animation sequence

1.  **0.0--0.6 s:** charging-point icon/station appears.
2.  **0.6--1.2 s:** EV car silhouette appears beside it.
3.  **1.2--2.0 s:** cable draws/connects from the charging point to the
    car; a short charging pulse travels along the cable.
4.  **2.0--2.7 s:** car battery indicator fills; cable disconnects.
5.  **2.7--3.3 s:** car moves forward and exits or moves across the
    frame.
6.  **3.3--3.8 s:** `EVision 2.0` wordmark and short tagline appear.
7.  Transition to landing page.

### Implementation

-   Build this with CSS/SVG, not a video or a complex 3D scene.
-   Use inline SVG for the charging station, cable, car and battery.
-   Animate `transform`, `stroke-dashoffset` and `opacity` with CSS
    keyframes.
-   Keep the animation self-contained in `IntroScreen`.
-   Add a **Skip intro** control.
-   Respect `prefers-reduced-motion`; show a static logo and proceed
    without motion.
-   Do not block the app if animation fails. A 3.8-second timeout or
    skip should always reach the landing page.

**Acceptance:** animation completes in under four seconds, looks
coherent at desktop and mobile sizes, and can always be skipped.

## Screen B --- Landing page

### Purpose

Explain why EVision exists and persuade a fleet operator, evaluator or
potential partner to explore the product.

### Layout

1.  **Navigation bar**
    -   EVision 2.0 logo.
    -   Links: Overview, Features, How It Works, Industry Impact.
    -   Login and Get Started buttons.
2.  **Hero section**
    -   Headline: **"Make every EV fleet decision count."**
    -   Supporting line: "Plan deliveries, assign the right electric
        vehicle, and account for energy, charging and estimated battery
        wear in one workflow."
    -   Primary CTA: **Optimize a Fleet** / **Get Started**.
    -   Secondary CTA: **Explore the Platform**.
    -   Right side: dashboard preview illustration or simplified
        route-and-fleet visual.
3.  **Problem section**
    -   Fleet operators must balance delivery commitments, vehicle
        range, payload, charging access and battery condition.
    -   Explain that optimizing only distance or time can overlook
        energy and battery-health considerations.
4.  **Why EVision?**
    -   Battery-aware vehicle assignment.
    -   Mixed two-wheeler and four-wheeler fleet support.
    -   Route and charging awareness.
    -   Explainable vehicle suitability ranking.
    -   What-if re-optimization.
5.  **How it works**
    -   Register vehicles and their battery/vehicle details.
    -   Enter delivery route and operational constraints.
    -   EVision evaluates feasible vehicles and routes.
    -   Review recommendations, charging stops and trade-offs.
6.  **Features**
    -   Fleet garage and vehicle profiles.
    -   Route planning and map visualization.
    -   BatteryLife Intelligence.
    -   Charging-station discovery and compatibility.
    -   Vehicle ranking and recommendation explanation.
    -   Baseline comparison and what-if analysis.
7.  **USP --- BatteryLife Intelligence**
    -   Explain that EVision includes an estimated relative battery-wear
        proxy in its decision-making.
    -   State clearly that the prototype's wear score is an optimization
        heuristic, not a measured battery degradation percentage or a
        substitute for BMS telemetry.
8.  **Industry relevance and business opportunity**
    -   Last-mile delivery and e-commerce fleets.
    -   Hyperlocal logistics and food delivery.
    -   Urban service and maintenance fleets.
    -   EV fleet operators and fleet-management providers.
    -   Potential future SaaS/API offering for fleet operators.
    -   Potential integrations with fleet telematics, BMS and charging
        networks.
9.  **Scalability**
    -   Start with one depot and a mixed fleet.
    -   Extend to multiple depots, larger fleets, historical demand and
        live traffic.
    -   Add verified charging-network integrations and BMS telemetry in
        future versions.
    -   Avoid unsupported claims about guaranteed cost savings or
        battery-life extension.
10. **Final CTA and footer**
    -   "Start optimizing your EV fleet."
    -   Get Started / Login.
    -   Small footer with project name and prototype disclaimer.

### Landing page copy guardrails

-   Use "designed to help", "estimated", "prototype" and "potential"
    where appropriate.
-   Do not claim that EVision is already deployed commercially.
-   Do not claim that it guarantees longer battery life, lower costs or
    a specific percentage of savings unless the team has measured and
    validated those results.
-   Do not claim that no other company offers battery analytics or EV
    routing. Position the USP as the integrated workflow and the
    prototype's battery-wear-aware dispatch decision.

## Screen C --- Login and sign-up

### Sign-up fields

-   Full name.
-   Email.
-   Password.
-   Confirm password.
-   Terms/privacy acknowledgement if required by the event prototype.

### Login fields

-   Email.
-   Password.
-   Show/hide password.
-   Remember-me checkbox only if supported by the chosen auth
    implementation.
-   Forgot-password link only if a real reset flow exists; otherwise
    show a clear "Ask the administrator / demo account" message.

### Validation and states

-   Required-field checks.
-   Valid email format.
-   Password minimum length and clear guidance.
-   Confirm-password match.
-   Inline field errors.
-   Loading state on submit.
-   Success and failure feedback.
-   Disable repeated submission while request is pending.

### Authentication integration

Preferred order: 1. Use the team's FastAPI auth endpoints if available.
2. If the backend uses JWT, store tokens using the agreed team security
approach and send `Authorization: Bearer <token>` on protected requests.
3. If auth is not ready, implement a clearly labelled demo mode with
seeded accounts or a temporary local session. Do not store raw passwords
in localStorage. 4. Keep auth calls behind an `authService` module so
the implementation can be swapped without rewriting pages.

**Backend contract to confirm with backend teammate:** -
`POST /api/auth/register` - `POST /api/auth/login` -
`GET /api/auth/me` - `POST /api/auth/logout` if server-side logout
exists

If the backend already has different endpoint names or payloads, follow
its actual contract rather than changing backend code to match this
illustrative list.

## Screen D --- Profile onboarding

Show this only for a new account that has not completed onboarding.

### Profile fields

-   Full name (pre-fill from sign-up).
-   Organization / fleet name (optional for prototype).
-   Phone number (optional unless required by the problem statement).
-   City / operating region.
-   Fleet role: Owner / Fleet Manager / Dispatcher / Other.
-   Default depot or operating base (optional; can be set on the
    dashboard).

### UX

-   Use a simple step indicator: `1. Profile` → `2. Add vehicles` →
    `3. Finish`.
-   Save progress if backend supports it.
-   Provide clear required/optional labels.
-   Do not ask for sensitive or unnecessary personal information.
-   On completion, continue to vehicle registration.

## Screen E --- Vehicle registration and garage

### Multi-vehicle behaviour

A user can register multiple vehicles. Onboarding should allow adding
the first vehicle and then choosing **Add another vehicle** or
**Continue to dashboard**. After onboarding, the same create/edit/remove
actions remain available from the dashboard.

### Vehicle form fields

Use fields that match the backend's vehicle model and the problem
statement. Suggested fields:

**Identity** - Vehicle display name / fleet ID. - Registration number
(optional for synthetic demo data). - Manufacturer. - Model. - Category:
Electric two-wheeler / Electric four-wheeler. - Vehicle subtype:
scooter, motorcycle, cargo two-wheeler, car, van, etc.

**Battery and range** - Battery capacity (kWh). - Current State of
Charge (SoC, %). - State of Health (SoH, %) --- label as
user-provided/estimated if no BMS integration exists. - Rated or
estimated range (km). - Energy consumption (kWh/km), if available or
derived from a verified spec record.

**Operational constraints** - Payload capacity (kg). - Availability:
Available / In Use / Charging / Maintenance. - Charging method: plug-in
/ battery swap / other. - Connector type, if applicable. - Maximum
charging power (kW), if known.

### Vehicle form behaviour

-   Validate numeric fields and sensible ranges.
-   SoC and SoH must be 0--100%.
-   Battery capacity, range and payload must be positive.
-   Do not silently invent missing vehicle specifications.
-   Allow "Unknown" for optional fields and visibly mark estimated
    values.
-   Add, edit, view details and remove vehicle.
-   Confirm before deletion.
-   Prevent removal if backend says the vehicle is assigned to an active
    job, or show a clear warning and let backend enforce the rule.
-   Use a vehicle list/grid with category filters.

### 2D/3D vehicle visual decision

For the five-hour sprint, prioritize reliable vehicle visuals over true
3D.

**Recommended implementation:** - Use a small set of consistent 2D SVG
illustrations or CSS silhouettes for scooter, motorcycle, cargo
two-wheeler, car and van. - Use a subtle hover/selection animation and a
selected-vehicle detail drawer. - If the team already has ready-to-use
3D assets and React Three Fiber configured, add one lightweight 3D
preview as progressive enhancement. - Do not spend hours modelling or
sourcing photorealistic 3D vehicles. - Always provide a fallback
illustration if a 3D asset fails to load.

**Acceptance:** multiple vehicles render correctly, each card shows its
type and battery status, clicking opens accurate details, and
add/edit/remove works.

## Screen F --- Main dashboard and route optimization workspace

This is the most important screen and should receive the largest share
of the sprint.

### Desktop layout

Use a clear two-column dashboard:

``` text
┌─────────────────────────────────────────────────────────────────────┐
│ Top bar: EVision | Dashboard | Fleet | Activity | Profile            │
├───────────────────────────────┬─────────────────────────────────────┤
│ LEFT: MY FLEET                │ RIGHT: ROUTE PLANNER                 │
│                               │                                     │
│ User / fleet summary          │ Current location / origin            │
│ Fleet stats                   │ Destination                           │
│                               │ Payload / priority / deadline         │
│ Vehicle cards                 │ [Find Best Route & EV]                 │
│  - Scooter                    │                                     │
│  - Cargo 2W                   │ Before search: route input + map      │
│  - Car / Van                  │                                     │
│                               │ After search:                         │
│ Selected vehicle detail       │ ┌──────────────────┬────────────────┐│
│ or recommendation ranking     │ │ ROUTE MAP        │ ROUTE REPORT   ││
│                               │ │ route + chargers │ metrics        ││
│                               │ │                  │ recommendation ││
│                               │ └──────────────────┴────────────────┘│
└───────────────────────────────┴─────────────────────────────────────┘
```

### Left side --- My Fleet

At the top: - User name and fleet/organization name. - Total registered
vehicles. - Available vehicles. - Average SoC and average SoH, if data
exists. - Add Vehicle button.

Vehicle cards: - Vehicle illustration based on category. - Display name
/ make / model. - 2W or 4W category. - SoC and SoH. - Range estimate. -
Payload capacity. - Availability badge. - More actions: View, Edit,
Remove.

When a vehicle is clicked: - Highlight the selected card. - Open a
detail panel or expanded card. - Show all registered vehicle fields. -
Do not navigate away from the route planner unnecessarily.

### Right side --- Route planner

#### Before route search

Inputs: - Current location / origin. - Destination. - Optional delivery
payload (kg). - Optional priority / deadline if supported by backend. -
Reserve SoC setting (default from backend or prototype configuration). -
Find Best Route & EV button.

Location entry: - Allow manual address/place text. - If map geocoding is
unavailable, allow latitude/longitude or select a demo location. - Do
not imply browser geolocation is available unless the user grants
permission. - Do not use the user's location automatically without
permission.

#### After route search

Split this area into:

**Panel 1 --- Map** - Draw the recommended road route using returned
route geometry. - Add origin and destination markers. - Show
charging-station markers along or near the route. - Use different marker
styles for compatible, incompatible or unknown-compatibility stations. -
Clicking a station opens its name, connector/method, power, operator and
data freshness where known. - Add route alternatives only if the backend
returns them. - Include a legend. - Show a clear empty/error state if
map tiles or route geometry cannot load.

**Panel 2 --- Route report** Show only values returned by the optimizer
or calculated by an agreed deterministic frontend/backend rule: -
Recommended route label. - Road distance (km). - Estimated travel
time. - Estimated energy required (kWh). - Starting SoC and estimated
arrival SoC. - Reserve SoC requirement and whether it is satisfied. -
Number of charging stops. - Recommended charging stations and detour
information. - Estimated charging time, if supported. - BatteryLife
relative wear score/proxy. - Feasibility status. - Short explanation of
why this route/vehicle is recommended.

Do not display a charging station as available unless its source
explicitly provides current availability. Otherwise label availability
as **Unknown / last reported**.

### Vehicle recommendation ranking

After optimization, transform the left fleet panel into a recommendation
view while retaining access to all vehicles.

-   Enlarge the recommended vehicle card.
-   Show its suitability score (0--100 only if the backend defines and
    returns this score).
-   Add a clear **Recommended for this route** label.
-   Show a concise reason: payload fit, battery reserve, energy
    estimate, route suitability and charging compatibility.
-   List other feasible vehicles below in ranked order.
-   Mark infeasible vehicles separately with the actual reason:
    insufficient payload, insufficient battery reserve, unavailable,
    incompatible charging, etc.
-   Do not rank an infeasible vehicle as a valid recommendation.
-   Scores must be explained and must not be presented as scientifically
    calibrated probabilities.

**Important:** the user's original idea is to recommend the best EV for
a particular route. EVision's wider project scope is fleet-level
optimization. The frontend should support both: 1. **Single-route
recommendation:** choose the best vehicle for one origin/destination
request. 2. **Fleet optimization:** when multiple deliveries are
supplied, show assignments across several vehicles if the backend
supports it.

### Dashboard interactions

-   Add vehicle → modal or dedicated form.
-   Click vehicle → details.
-   Edit/remove vehicle → actions with validation and confirmation.
-   Find route → loading state, API request, result view.
-   Change origin/destination/payload → mark old result stale until
    re-run.
-   Select another ranked vehicle → update map/report only if backend
    provides a route result for that vehicle; otherwise explain that a
    new optimization is required.
-   Run what-if → update a supported input and request a new
    optimization.
-   Reset route → clear route results and return to input state.

------------------------------------------------------------------------

## 6. Frontend/backend integration contract

Coordinate these interfaces with the backend teammate before
implementing final data wiring. The shapes below are suggested
contracts; use the backend's actual agreed schema.

### Vehicle

``` ts
type Vehicle = {
  id: number;
  display_name: string;
  manufacturer?: string;
  model?: string;
  category: "two_wheeler" | "four_wheeler";
  subtype?: string;
  battery_capacity_kwh: number;
  current_soc_percent: number;
  soh_percent?: number;
  range_km?: number;
  consumption_kwh_per_km?: number;
  payload_capacity_kg: number;
  charging_method?: "plug_in" | "swap" | "other";
  connector_type?: string;
  charging_power_kw?: number;
  availability: "available" | "in_use" | "charging" | "maintenance";
  data_quality?: "verified" | "estimated" | "user_provided";
};
```

### Route optimization request

``` ts
type OptimizeRequest = {
  origin: { latitude: number; longitude: number; label?: string };
  destination: { latitude: number; longitude: number; label?: string };
  payload_kg?: number;
  priority?: "normal" | "high" | "urgent";
  deadline?: string;
  reserve_soc_percent?: number;
  vehicle_ids?: number[];
  objective?: "balanced" | "distance" | "energy" | "battery_wear";
};
```

### Route optimization response

``` ts
type OptimizeResponse = {
  optimization_id: number | string;
  status: "success" | "partial" | "infeasible";
  recommended_vehicle_id?: number;
  suitability_score?: number;
  route: {
    distance_km: number;
    duration_minutes: number;
    geometry?: GeoJSON.LineString;
  };
  energy: {
    estimated_kwh: number;
    arrival_soc_percent?: number;
    reserve_soc_percent?: number;
  };
  battery_life?: {
    relative_wear_score?: number;
    explanation?: string;
    is_heuristic: true;
  };
  charging_stops: Array<{
    station_id: number | string;
    name: string;
    latitude: number;
    longitude: number;
    connector_compatible?: boolean;
    availability: "available" | "unavailable" | "unknown";
    detour_km?: number;
    estimated_charge_minutes?: number;
  }>;
  vehicle_rankings: Array<{
    vehicle_id: number;
    rank: number;
    score?: number;
    feasible: boolean;
    reasons: string[];
  }>;
  warnings?: string[];
};
```

If the backend's route geometry is not GeoJSON, agree on one format
before both teams integrate. Do not make the frontend guess coordinate
order.

### Suggested API service modules

``` text
src/services/
  apiClient.ts
  authService.ts
  profileService.ts
  vehicleService.ts
  optimizationService.ts
  chargingService.ts
```

Use environment variables for the backend base URL:

``` env
VITE_API_BASE_URL=http://localhost:8000
```

Do not hardcode production secrets or API keys in frontend source code.
Public map tile URLs may be visible by design; private API credentials
must remain on the backend.

------------------------------------------------------------------------

## 7. Suggested frontend folder structure

``` text
src/
├── app/
│   ├── App.tsx
│   ├── routes.tsx
│   └── providers.tsx
├── components/
│   ├── layout/
│   │   ├── AppShell.tsx
│   │   └── TopNav.tsx
│   ├── common/
│   │   ├── Button.tsx
│   │   ├── FormField.tsx
│   │   ├── StatusBadge.tsx
│   │   ├── LoadingState.tsx
│   │   └── EmptyState.tsx
│   ├── vehicles/
│   │   ├── VehicleCard.tsx
│   │   ├── VehicleIllustration.tsx
│   │   ├── VehicleForm.tsx
│   │   ├── VehicleDetailPanel.tsx
│   │   └── VehicleRanking.tsx
│   └── route/
│       ├── RouteInputPanel.tsx
│       ├── RouteMap.tsx
│       ├── RouteSummary.tsx
│       └── ChargingStationPopup.tsx
├── pages/
│   ├── IntroPage.tsx
│   ├── LandingPage.tsx
│   ├── LoginPage.tsx
│   ├── SignupPage.tsx
│   ├── OnboardingPage.tsx
│   └── DashboardPage.tsx
├── services/
│   ├── apiClient.ts
│   ├── authService.ts
│   ├── profileService.ts
│   ├── vehicleService.ts
│   └── optimizationService.ts
├── hooks/
│   ├── useAuth.ts
│   ├── useVehicles.ts
│   └── useOptimization.ts
├── types/
│   ├── auth.ts
│   ├── vehicle.ts
│   └── optimization.ts
├── data/
│   ├── demoVehicles.ts
│   └── demoOptimization.ts
├── styles/
│   └── index.css
└── main.tsx
```

Keep the structure lightweight. If creating all these files slows the
team down, start with fewer files and split components once the first
vertical workflow works.

------------------------------------------------------------------------

## 8. Five-hour implementation schedule

The schedule is deliberately aggressive. Build in priority order and
keep a working app at every checkpoint.

## Phase 0 --- 00:00--00:20 (20 min): Setup and contract lock

**Tasks** - Confirm the frontend repository and run command. - Confirm
backend base URL and actual endpoint names. - Agree on vehicle and
optimization response types with backend teammate. - Create routes,
global styles and basic app shell. - Add demo vehicle and demo
optimization fixtures. - Confirm map tile and routing geometry format.

**Deliverable** - App starts successfully. - Routes render placeholder
pages. - Frontend/backend contract is written down.

**Do not** - Redesign the backend schema. - Spend time on complex 3D or
a large UI library. - Wait for the backend to finish before using mock
data.

## Phase 1 --- 00:20--00:45 (25 min): Intro animation and landing page skeleton

**Tasks** - Build the SVG/CSS charging-point, cable, battery and car
animation. - Add skip and reduced-motion behaviour. - Build landing-page
navigation and hero. - Add anchor sections for Features, Why EVision,
Industry Impact and Scalability. - Wire Get Started and Login buttons to
routes.

**Deliverable** - Complete intro-to-landing flow. - Landing page
contains all essential project messaging, even if visual polish is
basic.

**Cut if late** - Complex parallax, video backgrounds and elaborate
scroll effects.

## Phase 2 --- 00:45--01:25 (40 min): Authentication and profile onboarding

**Tasks** - Build login and sign-up forms. - Add client-side
validation. - Connect actual auth endpoints if available. - Otherwise
add an explicit demo mode and mock auth service. - Build profile
onboarding step. - Add route guards and post-login redirection.

**Deliverable** - A new demo user can sign up/sign in, complete profile
and reach vehicle onboarding. - Returning user can log in and reach
dashboard.

**Cut if late** - Password reset UI unless the backend supports it. -
Social login and email verification unless already provided by the auth
provider.

## Phase 3 --- 01:25--02:10 (45 min): Vehicle registration and garage

**Tasks** - Build reusable vehicle form for two-wheelers and
four-wheelers. - Add category/subtype selection. - Add battery, SoC,
SoH, range, payload and charging fields. - Add vehicle card with SVG/CSS
illustration. - Add multiple-vehicle registration. - Add
view/edit/remove actions. - Load/save via backend or demo service.

**Deliverable** - User can register at least two different vehicle
types. - Vehicles display in a garage and can be selected, edited and
removed. - Vehicle details are visible.

**Cut if late** - True 3D models. Keep 2D illustrations and selection
interactions.

## Phase 4 --- 02:10--03:35 (85 min): Main dashboard, route input and map

**Tasks** - Build the two-column dashboard. - Add fleet summary and
vehicle garage on the left. - Add origin, destination, payload and
reserve inputs on the right. - Add route search button and loading/error
states. - Integrate Leaflet map. - Render origin/destination markers. -
Render returned route geometry. - Render charging station markers and
popups. - Use a demo route fixture if backend route service is not
ready.

**Deliverable** - User can enter a route and see a map with a route line
and charging station markers. - The map is usable on desktop and
mobile. - The dashboard still works if the external map or backend is
unavailable.

**Priority:** This is the highest-value implementation phase. Protect
its time.

## Phase 5 --- 03:35--04:20 (45 min): Recommendation, route report and ranking

**Tasks** - Connect Find Best Route & EV to the optimizer endpoint. -
Show recommended vehicle enlarged in the left panel. - Show other
vehicles in ranked order. - Separate infeasible vehicles and display
reasons. - Show route distance, time, estimated energy, arrival SoC,
reserve check, charging stops and relative wear score when returned. -
Add short explanation of the recommendation. - Label demo values and
heuristic wear values correctly.

**Deliverable** - One end-to-end route recommendation works. - User can
understand why the selected vehicle and route were recommended.

**Cut if late** - Fancy charts. Use clear metric cards and concise text.

## Phase 6 --- 04:20--04:45 (25 min): Integration and responsive pass

**Tasks** - Test signup/login → onboarding → add multiple vehicles →
dashboard → route search. - Verify API payloads and response parsing. -
Test loading, empty, error and infeasible states. - Fix desktop layout
and one mobile breakpoint. - Check form validation and vehicle deletion
confirmation. - Add a demo-data reset option if needed.

**Deliverable** - Primary user journey works from start to finish
without manual database edits.

## Phase 7 --- 04:45--05:00 (15 min): Freeze and demo preparation

**Tasks** - Stop adding features. - Fix only blockers. - Verify app
startup and backend URL. - Seed a known demo account, vehicles, route
and charging stations. - Prepare one short demo journey. - Ensure sample
data is visibly identified as demo data. - Keep a screenshot or local
fallback if map/network access fails.

**Deliverable** - Stable frontend ready for integration/demo.

------------------------------------------------------------------------

## 9. Priority matrix --- what must survive the deadline

  -----------------------------------------------------------------------
  Priority                Feature                 Rule
  ----------------------- ----------------------- -----------------------
  P0                      Dashboard route         Must work end-to-end
                          workflow                

  P0                      Vehicle registration    Must work
                          and multiple vehicles   

  P0                      Map route and charging  Must work with API or
                          markers                 demo fixture

  P0                      Recommended vehicle and Must be understandable
                          ranked alternatives     

  P0                      Landing page and intro  Intro may be
                                                  simplified, landing
                                                  content must exist

  P1                      Login/sign-up           Use backend auth if
                          integration             ready; otherwise
                                                  explicit demo auth

  P1                      Profile onboarding      Keep concise

  P1                      Vehicle detail drawer   Implement basic working
                          and edit/remove         versions

  P1                      Responsive layout       At least desktop and
                                                  mobile

  P2                      True 3D vehicle models  Only if assets and
                                                  setup already exist

  P2                      Charts and advanced     Add only after route
                          analytics               flow works

  P2                      Password reset/social   Only if auth provider
                          login                   supports it

  P2                      Complex page            Skip
                          transitions/parallax    
  -----------------------------------------------------------------------

**If behind schedule:** cut in this order: true 3D → advanced charts →
optional profile fields → elaborate animation details → nonessential
landing-page effects. Do not cut route optimization display, vehicle
feasibility information, or the working end-to-end flow.

------------------------------------------------------------------------

## 10. Demo data and fallback behaviour

Prepare a local fixture so the frontend can be demonstrated without
depending on every external service.

Suggested fictional demo vehicles:

  ID      Vehicle         Category     Battery   SoC   SoH   Payload
  ------- --------------- ---------- --------- ----- ----- ---------
  EV-01   City Scooter    2W             4 kWh   88%   96%    120 kg
  EV-02   Urban Scooter   2W           3.5 kWh   72%   82%    100 kg
  EV-03   Cargo EV        2W             6 kWh   91%   91%    180 kg
  EV-04   Electric Van    4W            35 kWh   84%   96%    700 kg
  EV-05   Delivery Van    4W            30 kWh   68%   78%    600 kg

These are **fictional prototype values**, not verified specifications
for real manufacturer models.

Fallback rules: - If auth API is unavailable, show demo mode clearly. -
If vehicle API is unavailable, load demo vehicles. - If optimizer API is
unavailable, load a labelled sample optimization result. - If route
geometry is unavailable, show a clear message and do not draw a fake
road route. - If charging-station availability is unknown, show
**Unknown**, not Available. - If map tiles fail, keep the route report
visible and show a map-unavailable state. - Do not mix demo and live
data without labelling the source.

------------------------------------------------------------------------

## 11. Acceptance checklist

### Intro and landing

-   [ ] Intro finishes in 3--4 seconds.
-   [ ] Skip intro works.
-   [ ] Reduced-motion preference is respected.
-   [ ] Landing page explains problem, features, Why EVision, USP,
    industry relevance, business opportunity and scalability.
-   [ ] Login and Get Started navigate correctly.

### Authentication and onboarding

-   [ ] Login and sign-up forms validate input.
-   [ ] Loading and error states work.
-   [ ] New user completes profile onboarding.
-   [ ] Returning user goes directly to dashboard.
-   [ ] Demo auth is clearly identified if used.

### Vehicles

-   [ ] Register 2W and 4W vehicles.
-   [ ] Register multiple vehicles.
-   [ ] View vehicle details.
-   [ ] Edit vehicle.
-   [ ] Remove vehicle with confirmation.
-   [ ] SoC, SoH, battery, payload and charging details are validated.
-   [ ] Estimated/user-provided data is labelled.

### Dashboard and optimization

-   [ ] Fleet summary and vehicle cards render.
-   [ ] Origin and destination can be entered.
-   [ ] Find Best Route & EV triggers optimization.
-   [ ] Recommended vehicle is visually prominent.
-   [ ] Other vehicles are ranked and infeasible vehicles show reasons.
-   [ ] Route line and charging markers render from real returned data.
-   [ ] Distance, time, energy, SoC/reserve and charging metrics are
    displayed when available.
-   [ ] BatteryLife is labelled as a relative heuristic/proxy.
-   [ ] Errors, empty results and infeasible results are handled.

### Demo readiness

-   [ ] One complete user journey works.
-   [ ] Demo fixtures are available.
-   [ ] No fake live-data claims.
-   [ ] No critical console errors.
-   [ ] App can be restarted reliably.

------------------------------------------------------------------------

## 12. Final build strategy

The best five-hour outcome is **not** the largest number of screens or
the most elaborate animation. It is a coherent product experience where
a judge can:

1.  Understand EVision from the landing page.
2.  Sign in or enter demo mode.
3.  Register multiple electric two-wheelers and four-wheelers.
4.  Enter a delivery route.
5.  See the recommended vehicle, route and charging points.
6.  Compare other vehicles and understand why they rank lower.
7.  See energy, reserve and estimated battery-wear considerations
    without misleading claims.

**Build order:** working dashboard and route flow first, vehicle garage
second, onboarding/auth third, landing/intro polish fourth. The visual
sequence can be built early as a small component, but do not let
animation or 3D assets consume the time needed for the core optimization
experience.

**Definition of done:** a stable, responsive frontend that completes the
primary demo journey in five minutes or less, with all sample data and
heuristic outputs clearly labelled.
