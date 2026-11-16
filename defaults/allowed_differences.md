# Default allowed differences

These platform conventions are not parity bugs. Record them in `diffs` with `"allowed": true` and do not let them change a verdict. QA can add more under `allowed_differences` in the config.

- Back button: the iOS navigation back chevron versus the Android system back or toolbar arrow.
- System pickers: native date, time and option pickers look different on each platform.
- Status bar: clock, battery, signal and notch or camera cutout.
- Keyboard: the on-screen keyboard layout, its suggestions bar and its return key label.
- Permission prompts: system dialogs for notifications, location, camera and tracking, and their wording.
- Safe areas and fonts: different system fonts, spacing and safe-area insets with the same content.
- Share sheet and system dialogs opened by the OS rather than the app.

Not allowed (always a diff): different app wording, a missing or extra button, a different step order, or a different value (price, count, date, status).
