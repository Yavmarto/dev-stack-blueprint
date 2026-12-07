# Add-on: mobile apps (optional)
For stacks that ship iOS/Android apps.
- Toolchains: Xcode + one simulator runtime, Android SDK + one emulator, your cross-platform SDK (Flutter/React Native…).
- Release: the generic release flow publishes to **TestFlight** (App Store Connect API key) and **Google Play internal testing** (service-account JSON). Keep store keys only on the dev server.
- RAM: at most one simulator/emulator at a time; `loadout.py` switches backend + device sets (edit the table at the top).
- Automation: `devauto nightly-build` / `nightly-qa` and the weekly `pub outdated` check in `scripts/automation` are mobile-specific; disable them for other stacks.
