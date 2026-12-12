# Integrating these updates into your existing Workpeg peg

This package was assembled from the original `tour-peg.zip`, with the reviewed
TourPeg dashboard and documentation updates overlaid. The original project
configuration, UI modules, backend source, and `function/tours.db` were retained.

## Before updating the existing development peg

1. Keep a separate backup of your current local project folder.
2. In Workpeg, confirm you are working in the existing `tour-peg` peg.
3. Do not create a new peg or change `namespace` in `workpeg.json`.
4. Do not delete or replace `function/tours.db`; it is retained from the
   original archive, but the live Workpeg account may use separate cloud data.
5. Compare the files in this package with the current source attached to the
   existing peg before publishing. If the cloud source has newer edits, merge
   those first rather than overwriting them.

## Files updated in this integrated package

- `ui/pages/home.py`: replaces the generic customer-focused home screen with
  links to Tours, Bookings, and Team Schedule.
- `README.md`: updated project overview and development notes.
- `PROJECT_SPEC.md`: consolidated MVP requirements.
- `IMPLEMENTATION_NOTES.md`: implementation status and known gaps.

All other files are carried forward from the original archive.

## Important implementation status

This is a source-code integration package, not a direct change to your hosted
Workpeg account. I cannot sign in to or publish to your Workpeg account from
this chat. You must import/sync these source changes using your Workpeg
development workflow.

The package does not claim that visitor self-service ticket sales, a payment
gateway, QR ticket validation, or a unified Workpeg/cloud database are already
implemented. The existing backend SQLite prototype and Workpeg UI data
integration still need to be connected and tested.

## After syncing

- Build and run the project using the commands documented by your installed
  Workpeg CLI version and the project's `AGENTS.md` instructions.
- Test Tours, Bookings, and Schedule with non-production/test records.
- Confirm existing records are still present before making further changes.
