# Default allowed differences

These platform conventions are not parity bugs. Record them in `diffs` with `"allowed": true` and do not let them change a verdict. QA can add more under `allowed_differences` in the config.

- Back button: the iOS navigation back chevron versus the Android system back or toolbar arrow.
- System pickers: native date, time and option pickers look different on each platform.
- Status bar: clock, battery, signal and notch or camera cutout.
- Keyboard: the on-screen keyboard layout, its suggestions bar and its return key label.
- Permission prompts: system dialogs for notifications, location, camera and tracking, and their wording.
- System fonts and safe areas: the glyph shapes and the inset around the notch differ. Sizes and gaps are still measured in logical units (pt = dp = px) and compared with the tolerance in the config (`tolerances`, 1 unit by default). A gap or size outside the tolerance is a UI difference, not an allowed one.
- Share sheet and system dialogs opened by the OS rather than the app.

Not allowed (always a diff): spacing, size or colour beyond the tolerance, different app wording, a missing or extra button, a different step order, or a different value (price, count, date, status).
