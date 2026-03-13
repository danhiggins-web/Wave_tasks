## What trade-offs did you make due to time constraints?

- I tried to cover the main ideas clearly instead of going very deep into every technical detail.
- Focused on Windows and macOS scripts so I could make those two cleaner and easier to follow.
- I used simple placeholders for external systems instead of building full live integrations.
- I aimed for practical scripts that show the approach, even if they are not fully enterprise-ready yet.

## How would you productionize your solution at scale?

- Move secrets out of scripts and store them in a secure company-managed location.
- Improve logging so support teams can quickly see what happened on each device.
- Add automated testing and release checks before deploying script changes (unit tests).
- Add safer retry logic for actions that depend on external services.
- Replace CSV-only tracking with a proper source of truth for device inventory.
- Roll out updates in stages and add stop/rollback steps if failure rates spike.

## What would you improve if given more time?

- Add more testing so changes are safer before rollout.
- Add a ChromeOS option so the approach covers all requested platforms.
- Track more useful compliance details to make follow-up work easier for IT Support.
- Create a couple of simpler diagrams for different audiences (technical and non-technical).
- Add deployment notes and service desk runbooks.
